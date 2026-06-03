#!/usr/bin/env python3
"""
SlipOCR AI Setup Wizard
Interactive wizard to configure secrets, passwords, connections, and create the first admin user.
"""

import os
import sys
import secrets
import string
import subprocess
import time
from pathlib import Path
from dotenv import load_dotenv, set_key

# Colors for terminal output
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def print_header(text):
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*60}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{text.center(60)}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*60}{Colors.ENDC}\n")

def print_step(step_num, text):
    print(f"{Colors.OKCYAN}[Step {step_num}] {text}{Colors.ENDC}")

def print_success(text):
    print(f"{Colors.OKGREEN}✓ {text}{Colors.ENDC}")

def print_warning(text):
    print(f"{Colors.WARNING}⚠ {text}{Colors.ENDC}")

def print_error(text):
    print(f"{Colors.FAIL}✗ {text}{Colors.ENDC}")

def get_input(prompt, default=None, required=False, hide_input=False):
    """Get user input with optional default and validation."""
    while True:
        if default is not None:
            display_prompt = f"{prompt} [{default}]: "
        else:
            display_prompt = f"{prompt}: "
        
        if hide_input:
            import getpass
            value = getpass.getpass(display_prompt)
        else:
            value = input(display_prompt)
        
        if not value and default:
            return default
        
        if not value and required:
            print_error("This field is required. Please try again.")
            continue
        
        return value

def generate_secure_password(length=16):
    """Generate a secure random password."""
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(secrets.choice(alphabet) for _ in range(length))

def check_docker():
    """Check if Docker and Docker Compose are installed."""
    try:
        result = subprocess.run(['docker', '--version'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print_success(f"Docker found: {result.stdout.strip()}")
            return True
    except (subprocess.SubprocessError, FileNotFoundError):
        pass
    
    print_error("Docker not found. Please install Docker first:")
    print("  - Linux: https://docs.docker.com/engine/install/")
    print("  - macOS: https://docs.docker.com/desktop/install/mac-install/")
    print("  - Windows: https://docs.docker.com/desktop/install/windows-install/")
    return False

def check_docker_compose():
    """Check if Docker Compose is available."""
    try:
        result = subprocess.run(['docker', 'compose', 'version'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print_success(f"Docker Compose found: {result.stdout.strip()}")
            return True
    except (subprocess.SubprocessError, FileNotFoundError):
        pass
    
    # Try old docker-compose command
    try:
        result = subprocess.run(['docker-compose', '--version'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print_success(f"Docker Compose found: {result.stdout.strip()}")
            return True
    except (subprocess.SubprocessError, FileNotFoundError):
        pass
    
    print_warning("Docker Compose not found. Will use 'docker compose' or 'docker-compose' as available.")
    return True

def setup_environment_file(env_path):
    """Create or update .env file with user inputs."""
    print_header("ENVIRONMENT CONFIGURATION")
    
    # Load existing env if present
    config = {}
    if os.path.exists(env_path):
        load_dotenv(env_path)
        config = {
            'DB_USER': os.getenv('DB_USER', 'slipocr'),
            'DB_PASSWORD': os.getenv('DB_PASSWORD', ''),
            'DB_NAME': os.getenv('DB_NAME', 'slipocr_db'),
            'SECRET_KEY': os.getenv('SECRET_KEY', ''),
            'ANTHROPIC_API_KEY': os.getenv('ANTHROPIC_API_KEY', ''),
            'ADMIN_EMAIL': os.getenv('ADMIN_EMAIL', 'admin@local.dev'),
            'ADMIN_PASSWORD': os.getenv('ADMIN_PASSWORD', ''),
        }
        print_warning("Existing .env file found. Current values shown in brackets.")
    
    print_step(1, "Database Configuration")
    config['DB_USER'] = get_input("PostgreSQL Username", default=config.get('DB_USER', 'slipocr'), required=True)
    config['DB_NAME'] = get_input("PostgreSQL Database Name", default=config.get('DB_NAME', 'slipocr_db'), required=True)
    
    if config.get('DB_PASSWORD'):
        print_warning(f"Current DB Password: {'*' * len(config['DB_PASSWORD'])}")
        change_pwd = get_input("Change database password? (y/n)", default='n')
        if change_pwd.lower() == 'y':
            config['DB_PASSWORD'] = get_input("New Database Password", hide_input=True, required=True)
    else:
        auto_gen = get_input("Auto-generate secure database password? (y/n)", default='y')
        if auto_gen.lower() == 'y':
            config['DB_PASSWORD'] = generate_secure_password(20)
            print_success(f"Generated password: {config['DB_PASSWORD']}")
        else:
            config['DB_PASSWORD'] = get_input("Database Password", hide_input=True, required=True)
    
    print_step(2, "Application Security")
    if config.get('SECRET_KEY'):
        print_warning("Current SECRET_KEY exists")
        change_key = get_input("Generate new SECRET_KEY? (y/n)", default='n')
        if change_key.lower() == 'y':
            config['SECRET_KEY'] = secrets.token_urlsafe(32)
            print_success(f"Generated new SECRET_KEY")
    else:
        config['SECRET_KEY'] = secrets.token_urlsafe(32)
        print_success("Generated new SECRET_KEY")
    
    print_step(3, "AI Provider Configuration")
    print("SlipOCR supports multiple AI backends:")
    print("  - Claude API (Anthropic): High accuracy, paid")
    print("  - Ollama (Local): Free, private, requires qwen2-vl/qwen2.5 models")
    print("  - Both can be used together")
    
    config['ANTHROPIC_API_KEY'] = get_input(
        "Anthropic API Key (leave empty to use only Ollama)", 
        default=config.get('ANTHROPIC_API_KEY', ''),
        required=False
    )
    
    if not config['ANTHROPIC_API_KEY']:
        print_warning("No Anthropic API key provided. Ensure you have Ollama running with qwen2-vl and qwen2.5 models.")
        print("  Run: ollama pull qwen2-vl:7b")
        print("  Run: ollama pull qwen2.5:7b")
    
    print_step(4, "Admin User Configuration")
    config['ADMIN_EMAIL'] = get_input(
        "Admin Email Address", 
        default=config.get('ADMIN_EMAIL', 'admin@local.dev'),
        required=True
    )
    
    if config.get('ADMIN_PASSWORD'):
        print_warning(f"Current Admin Password: {'*' * len(config['ADMIN_PASSWORD'])}")
        change_pwd = get_input("Change admin password? (y/n)", default='n')
        if change_pwd.lower() == 'y':
            config['ADMIN_PASSWORD'] = get_input("New Admin Password", hide_input=True, required=True)
    else:
        auto_gen = get_input("Auto-generate secure admin password? (y/n)", default='y')
        if auto_gen.lower() == 'y':
            config['ADMIN_PASSWORD'] = generate_secure_password(16)
            print_success(f"Generated password: {config['ADMIN_PASSWORD']}")
        else:
            config['ADMIN_PASSWORD'] = get_input("Admin Password", hide_input=True, required=True)
    
    # Write to .env file
    print_step(5, "Writing Configuration")
    
    env_content = f"""# SlipOCR AI Environment Configuration
# Generated by setup_wizard.py on {time.strftime('%Y-%m-%d %H:%M:%S')}

# Database Configuration
DB_USER={config['DB_USER']}
DB_PASSWORD={config['DB_PASSWORD']}
DB_NAME={config['DB_NAME']}

# Application Security
SECRET_KEY={config['SECRET_KEY']}

# AI Provider Configuration
ANTHROPIC_API_KEY={config['ANTHROPIC_API_KEY']}

# Admin User Configuration
ADMIN_EMAIL={config['ADMIN_EMAIL']}
ADMIN_PASSWORD={config['ADMIN_PASSWORD']}

# Optional: Custom Ports (uncomment to change)
# DB_PORT=5432
# APP_PORT=8000
# CHROMA_PORT=8001
# OLLAMA_PORT=11434
"""
    
    with open(env_path, 'w') as f:
        f.write(env_content)
    
    print_success(f"Configuration saved to {env_path}")
    
    # Set proper permissions on .env file
    os.chmod(env_path, 0o600)
    print_success("Set .env file permissions to 600 (owner read/write only)")
    
    return config

def initialize_docker_volumes():
    """Initialize Docker volumes."""
    print_step(6, "Initializing Docker Volumes")
    
    try:
        subprocess.run(['docker', 'volume', 'create', 'slipocr_postgres_data'], check=True, capture_output=True)
        subprocess.run(['docker', 'volume', 'create', 'slipocr_chroma_data'], check=True, capture_output=True)
        subprocess.run(['docker', 'volume', 'create', 'slipocr_ollama_data'], check=True, capture_output=True)
        print_success("Docker volumes created")
    except subprocess.CalledProcessError as e:
        print_warning(f"Could not create volumes: {e}")
        print("Volumes will be created automatically when starting containers")

def pull_ollama_models():
    """Pull required Ollama models."""
    print_step(7, "Setting up Ollama Models")
    
    print("This will pull qwen2-vl:7b and qwen2.5:7b models (~8GB total).")
    print("This may take several minutes depending on your internet connection.")
    
    pull_models = get_input("Pull Ollama models now? (y/n)", default='y')
    
    if pull_models.lower() != 'y':
        print_warning("Skipping Ollama model download. Remember to run manually later:")
        print("  docker exec -it slipocr_ollama ollama pull qwen2-vl:7b")
        print("  docker exec -it slipocr_ollama ollama pull qwen2.5:7b")
        return
    
    # Start Ollama container temporarily to pull models
    print("Starting Ollama container to pull models...")
    
    try:
        # Pull models inside the container after it starts
        print("Note: Models will be pulled when the container starts.")
        print("You can monitor progress with: docker logs slipocr_ollama")
        
        # Create a script to run inside container
        init_script = """
#!/bin/bash
echo "Waiting for Ollama to be ready..."
sleep 5
echo "Pulling qwen2-vl:7b..."
ollama pull qwen2-vl:7b
echo "Pulling qwen2.5:7b..."
ollama pull qwen2.5:7b
echo "Models ready!"
"""
        script_path = Path('/tmp/ollama_init.sh')
        script_path.write_text(init_script)
        os.chmod(script_path, 0o755)
        
        print_success("Ollama initialization script created at /tmp/ollama_init.sh")
        print("Run after starting containers: docker cp /tmp/ollama_init.sh slipocr_ollama:/tmp/ && docker exec slipocr_ollama /tmp/ollama_init.sh")
        
    except Exception as e:
        print_error(f"Failed to setup Ollama: {e}")

def start_services():
    """Start all Docker services."""
    print_step(8, "Starting Services")
    
    start_now = get_input("Start SlipOCR services now? (y/n)", default='y')
    
    if start_now.lower() != 'y':
        print_warning("Services not started. To start later, run:")
        print("  docker compose up -d")
        return
    
    print("Starting containers...")
    try:
        result = subprocess.run(['docker', 'compose', 'up', '-d'], check=True, capture_output=True, text=True)
        print_success("Containers started successfully!")
        print(result.stdout)
    except subprocess.CalledProcessError as e:
        print_error(f"Failed to start containers: {e}")
        print("Try: docker compose up -d")
        return False
    
    return True

def wait_for_services(timeout=60):
    """Wait for services to be healthy."""
    print_step(9, "Waiting for Services to be Ready")
    
    print("Waiting for database to be healthy...")
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        try:
            result = subprocess.run(
                ['docker', 'inspect', '--format', '{{.State.Health.Status}}', 'slipocr_db'],
                capture_output=True, text=True
            )
            if 'healthy' in result.stdout:
                print_success("Database is healthy!")
                break
        except Exception:
            pass
        
        time.sleep(2)
        print(".", end="", flush=True)
    else:
        print_warning("Database health check timed out. It may still be starting.")
    
    print("\nWaiting for application to start...")
    time.sleep(10)  # Give app time to initialize
    
    return True

def display_summary(config):
    """Display setup summary."""
    print_header("SETUP COMPLETE")
    
    print(f"""
{Colors.OKGREEN}SlipOCR AI has been successfully configured!{Colors.ENDC}

{Colors.BOLD}Access Information:{Colors.ENDC}
  Application URL: http://localhost:8000
  Admin Email:     {config['ADMIN_EMAIL']}
  Admin Password:  {config['ADMIN_PASSWORD']}

{Colors.BOLD}Database Connection:{Colors.ENDC}
  Host: localhost
  Port: 5432
  User: {config['DB_USER']}
  Database: {config['DB_NAME']}
  Password: {config['DB_PASSWORD']}

{Colors.BOLD}Services:{Colors.ENDC}
  - PostgreSQL (with pgvector): localhost:5432
  - ChromaDB: localhost:8001
  - Ollama: localhost:11434
  - FastAPI App: localhost:8000

{Colors.BOLD}Next Steps:{Colors.ENDC}
  1. If using Ollama, pull models:
     docker exec -it slipocr_ollama ollama pull qwen2-vl:7b
     docker exec -it slipocr_ollama ollama pull qwen2.5:7b
  
  2. Access the web interface: http://localhost:8000
  
  3. Login with admin credentials above
  
  4. Create your first project and upload documents

{Colors.BOLD}Useful Commands:{Colors.ENDC}
  View logs:      docker compose logs -f
  Stop services:  docker compose down
  Restart:        docker compose restart
  Backup DB:      docker exec slipocr_db pg_dump -U {config['DB_USER']} {config['DB_NAME']} > backup.sql

{Colors.WARNING}Security Note:{Colors.ENDC}
  - Save your passwords in a secure location
  - The .env file has restricted permissions (600)
  - Change default passwords before production deployment
""")

def main():
    """Main setup wizard function."""
    print_header("SlipOCR AI Setup Wizard")
    
    print("""
Welcome to the SlipOCR AI Setup Wizard!

This wizard will help you:
  ✓ Configure database and security settings
  ✓ Set up AI provider credentials
  ✓ Create admin user account
  ✓ Initialize Docker containers
  ✓ Pull required AI models

Let's get started!
""")
    
    # Check prerequisites
    if not check_docker():
        sys.exit(1)
    
    check_docker_compose()
    
    # Define paths
    base_dir = Path(__file__).parent
    env_path = base_dir / '.env'
    
    # Setup environment
    config = setup_environment_file(env_path)
    
    # Initialize Docker
    initialize_docker_volumes()
    
    # Setup Ollama models
    pull_ollama_models()
    
    # Start services
    if not start_services():
        print_warning("Services could not be started automatically.")
        print("Please review the error messages and try: docker compose up -d")
    else:
        # Wait for services
        wait_for_services()
    
    # Display summary
    display_summary(config)
    
    print(f"\n{Colors.OKGREEN}Setup complete! Enjoy using SlipOCR AI.{Colors.ENDC}\n")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n{Colors.WARNING}Setup interrupted by user.{Colors.ENDC}")
        sys.exit(0)
    except Exception as e:
        print(f"\n{Colors.FAIL}Unexpected error: {e}{Colors.ENDC}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
