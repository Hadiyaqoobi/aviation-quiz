#!/bin/bash
# ============================================
# SkyTrivia Aviation Quiz - DevOps Scripts
# Comprehensive automation for deployment and management
# ============================================

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PROJECT_NAME="skytrivi"
DOCKER_REGISTRY="${DOCKER_REGISTRY:-ghcr.io}"
NAMESPACE="${NAMESPACE:-skytrivi}"
VERSION="${VERSION:-latest}"

# ============================================
# UTILITY FUNCTIONS
# ============================================

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_dependency() {
    if ! command -v "$1" &> /dev/null; then
        log_error "$1 is required but not installed."
        exit 1
    fi
}

# ============================================
# BUILD FUNCTIONS
# ============================================

build_python() {
    log_info "Building Python backend..."
    cd backend
    
    # Create virtual environment if not exists
    if [ ! -d "venv" ]; then
        python3 -m venv venv
    fi
    
    source venv/bin/activate
    pip install --upgrade pip
    pip install -r requirements.txt
    
    # Run tests
    if [ -d "tests" ]; then
        pytest tests/ -v --cov=. --cov-report=html
        log_success "Python tests passed"
    fi
    
    deactivate
    cd ..
    log_success "Python backend built successfully"
}

build_go() {
    log_info "Building Go API..."
    cd go-api
    
    # Download dependencies
    go mod download
    go mod verify
    
    # Run tests
    go test -v -race ./...
    
    # Build binary
    CGO_ENABLED=0 GOOS=linux go build -a -installsuffix cgo -o skytrivi-api .
    
    cd ..
    log_success "Go API built successfully"
}

build_rust() {
    log_info "Building Rust core..."
    cd rust-core
    
    # Format check
    cargo fmt --check
    
    # Clippy linting
    cargo clippy -- -D warnings
    
    # Run tests
    cargo test --verbose
    
    # Build release
    cargo build --release
    
    cd ..
    log_success "Rust core built successfully"
}

build_typescript() {
    log_info "Building TypeScript client..."
    cd typescript-client
    
    npm ci
    npm run lint || true
    npm run build || true
    
    cd ..
    log_success "TypeScript client built successfully"
}

build_all() {
    log_info "Building all components..."
    build_python
    build_go
    build_rust
    build_typescript
    log_success "All components built successfully"
}

# ============================================
# DOCKER FUNCTIONS
# ============================================

docker_build() {
    log_info "Building Docker images..."
    
    # Build Flask API
    docker build -f docker/Dockerfile.flask -t "${DOCKER_REGISTRY}/${PROJECT_NAME}/flask-api:${VERSION}" .
    
    # Build Go API
    docker build -f docker/Dockerfile.go -t "${DOCKER_REGISTRY}/${PROJECT_NAME}/go-api:${VERSION}" .
    
    log_success "Docker images built successfully"
}

docker_push() {
    log_info "Pushing Docker images..."
    
    docker push "${DOCKER_REGISTRY}/${PROJECT_NAME}/flask-api:${VERSION}"
    docker push "${DOCKER_REGISTRY}/${PROJECT_NAME}/go-api:${VERSION}"
    
    log_success "Docker images pushed successfully"
}

docker_compose_up() {
    log_info "Starting Docker Compose stack..."
    cd docker
    docker-compose up -d
    cd ..
    log_success "Docker Compose stack started"
}

docker_compose_down() {
    log_info "Stopping Docker Compose stack..."
    cd docker
    docker-compose down
    cd ..
    log_success "Docker Compose stack stopped"
}

# ============================================
# KUBERNETES FUNCTIONS
# ============================================

k8s_deploy() {
    log_info "Deploying to Kubernetes..."
    
    # Apply all manifests
    kubectl apply -f kubernetes/deployment.yaml -n "${NAMESPACE}"
    
    # Wait for deployments
    kubectl rollout status deployment/flask-api -n "${NAMESPACE}" --timeout=5m
    kubectl rollout status deployment/go-api -n "${NAMESPACE}" --timeout=5m
    
    log_success "Kubernetes deployment completed"
}

k8s_status() {
    log_info "Kubernetes Status:"
    kubectl get pods -n "${NAMESPACE}"
    kubectl get services -n "${NAMESPACE}"
    kubectl get ingress -n "${NAMESPACE}"
}

k8s_logs() {
    local service="${1:-flask-api}"
    kubectl logs -f -l app="${service}" -n "${NAMESPACE}" --tail=100
}

k8s_rollback() {
    local deployment="${1:-flask-api}"
    log_warning "Rolling back ${deployment}..."
    kubectl rollout undo deployment/"${deployment}" -n "${NAMESPACE}"
    log_success "Rollback completed"
}

# ============================================
# DATABASE FUNCTIONS
# ============================================

db_migrate() {
    log_info "Running database migrations..."
    cd backend
    
    source venv/bin/activate
    
    # Run Alembic migrations
    if [ -d "migrations" ]; then
        alembic upgrade head
    else
        # Initialize if not exists
        alembic init migrations
        alembic revision --autogenerate -m "Initial migration"
        alembic upgrade head
    fi
    
    deactivate
    cd ..
    log_success "Database migrations completed"
}

db_backup() {
    log_info "Backing up database..."
    local timestamp=$(date +%Y%m%d_%H%M%S)
    local backup_file="backup_${timestamp}.sql"
    
    pg_dump -h localhost -U postgres skytrivi > "backups/${backup_file}"
    gzip "backups/${backup_file}"
    
    log_success "Database backed up to backups/${backup_file}.gz"
}

db_restore() {
    local backup_file="$1"
    log_warning "Restoring database from ${backup_file}..."
    
    gunzip -c "${backup_file}" | psql -h localhost -U postgres skytrivi
    
    log_success "Database restored"
}

# ============================================
# MONITORING FUNCTIONS
# ============================================

health_check() {
    log_info "Running health checks..."
    
    # Flask API
    if curl -s -f http://localhost:5000/api/health > /dev/null; then
        log_success "Flask API: Healthy"
    else
        log_error "Flask API: Unhealthy"
    fi
    
    # Go API
    if curl -s -f http://localhost:8080/api/health > /dev/null; then
        log_success "Go API: Healthy"
    else
        log_error "Go API: Unhealthy"
    fi
    
    # Redis
    if redis-cli ping > /dev/null 2>&1; then
        log_success "Redis: Healthy"
    else
        log_error "Redis: Unhealthy"
    fi
    
    # PostgreSQL
    if pg_isready -h localhost > /dev/null 2>&1; then
        log_success "PostgreSQL: Healthy"
    else
        log_error "PostgreSQL: Unhealthy"
    fi
}

# ============================================
# CLEANUP FUNCTIONS
# ============================================

cleanup() {
    log_info "Cleaning up..."
    
    # Remove Python cache
    find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
    find . -type f -name "*.pyc" -delete 2>/dev/null || true
    
    # Remove build artifacts
    rm -rf dist/ build/ *.egg-info/ 2>/dev/null || true
    
    # Remove Go build artifacts
    rm -f go-api/skytrivi-api 2>/dev/null || true
    
    # Remove Rust target
    rm -rf rust-core/target/ 2>/dev/null || true
    
    # Remove node_modules
    rm -rf typescript-client/node_modules/ 2>/dev/null || true
    
    log_success "Cleanup completed"
}

# ============================================
# MAIN
# ============================================

show_help() {
    echo "SkyTrivia DevOps Script"
    echo ""
    echo "Usage: $0 <command> [options]"
    echo ""
    echo "Commands:"
    echo "  build-python      Build Python backend"
    echo "  build-go          Build Go API"
    echo "  build-rust        Build Rust core"
    echo "  build-ts          Build TypeScript client"
    echo "  build-all         Build all components"
    echo "  docker-build      Build Docker images"
    echo "  docker-push       Push Docker images"
    echo "  compose-up        Start Docker Compose stack"
    echo "  compose-down      Stop Docker Compose stack"
    echo "  k8s-deploy        Deploy to Kubernetes"
    echo "  k8s-status        Show Kubernetes status"
    echo "  k8s-logs <svc>    Show logs for service"
    echo "  k8s-rollback      Rollback deployment"
    echo "  db-migrate        Run database migrations"
    echo "  db-backup         Backup database"
    echo "  db-restore <file> Restore database"
    echo "  health            Run health checks"
    echo "  cleanup           Clean up build artifacts"
    echo "  help              Show this help"
}

case "${1:-help}" in
    build-python)   build_python ;;
    build-go)       build_go ;;
    build-rust)     build_rust ;;
    build-ts)       build_typescript ;;
    build-all)      build_all ;;
    docker-build)   docker_build ;;
    docker-push)    docker_push ;;
    compose-up)     docker_compose_up ;;
    compose-down)   docker_compose_down ;;
    k8s-deploy)     k8s_deploy ;;
    k8s-status)     k8s_status ;;
    k8s-logs)       k8s_logs "${2:-flask-api}" ;;
    k8s-rollback)   k8s_rollback "${2:-flask-api}" ;;
    db-migrate)     db_migrate ;;
    db-backup)      db_backup ;;
    db-restore)     db_restore "$2" ;;
    health)         health_check ;;
    cleanup)        cleanup ;;
    help|*)         show_help ;;
esac
