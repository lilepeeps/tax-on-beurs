---
description: Co-development workflow instructions for HVECORE project development with GitHub Copilot and Spec Kit integration
applyTo: '**'
---

# Co-Development Instructions for HVECORE

## Purpose

This file serves as persistent memory and reference guide for co-development sessions with GitHub Copilot, ensuring consistency in development workflows, testing approaches, and adherence to HVECORE project standards.

## Project Context & Standards

### Technology Stack References
- **Primary Language**: Python (using uv for environment management)
- **Package Management**: Dumpty (for HVECORE components)
- **Cloud Platform**: Azure (Azure-first architecture)
- **Development Tools**: VS Code with GitHub Copilot
- **Specification Management**: GitHub Spec Kit
- **Version Control**: Git with Azure DevOps integration

### Environment Setup Commands
```powershell
# Activate Python environment
& C:/Users/pemaynar/HVECORE/.venv/Scripts/Activate.ps1

# Verify environment
uv --version
python --version
```

## Development Workflow Standards

### 1. Spec Kit Integration Requirements
When working on new features or components:

1. **Always start with specification** using Spec Kit commands:
   ```text
   /speckit.specify [feature description]
   /speckit.plan [after specification]
   /speckit.tasks [after planning]
   /speckit.implement [final implementation]
   ```

2. **Validate with constitution** - Ensure all development aligns with project constitution in `.specify/memory/constitution.md`

3. **Use structured approach** - Follow the Spec-Driven Development methodology consistently

### 2. Testing Standards & Consistency

#### Frontend Testing
```powershell
# Standard frontend test execution
cd frontend
npm test
npm run test:e2e
```

#### Backend Testing
```powershell
# Standard backend test execution
python -m pytest tests/ -v
python -m pytest tests/integration/ --verbose
```

#### Full Stack Integration Testing
```powershell
# Start backend first
python -m uvicorn main:app --reload --port 8000

# In separate terminal - start frontend
cd frontend
npm start

# Run integration tests
python -m pytest tests/integration/full_stack/ -v
```

### 3. Terminal Usage Standards

#### Required Terminal Sessions
Always maintain these terminal sessions during development:

1. **Primary Development Terminal** (PowerShell with Python venv activated)
2. **Backend Service Terminal** (for running services)
3. **Frontend Development Terminal** (for Node.js/frontend tasks)
4. **Testing Terminal** (dedicated for running tests)

#### Standard Port Allocations
- **Backend API**: Port 8000
- **Frontend Dev Server**: Port 3000
- **Test Services**: Port 8001
- **Database/Storage**: Port 5432 (PostgreSQL) / 1433 (SQL Server)

### 4. Code Quality & Standards

#### Required Checks Before Commits
```powershell
# Python code quality
python -m black . --check
python -m flake8 src/
python -m mypy src/

# Frontend code quality (if applicable)
npm run lint
npm run type-check

# Security scans
python -m safety check
```

#### Documentation Requirements
- All new functions/classes must include docstrings
- README updates for new features
- API documentation updates for endpoint changes
- Spec Kit artifacts maintained in `.specify/`

## Development Session Checklist

### Session Start
- [ ] Activate Python virtual environment
- [ ] Verify all required services are running
- [ ] Check latest commits and pull any updates
- [ ] Review active Spec Kit specifications
- [ ] Confirm testing environment is ready

### During Development
- [ ] Follow Spec-Driven Development workflow
- [ ] Run tests after each significant change
- [ ] Use consistent terminal sessions for different tasks
- [ ] Maintain code quality standards
- [ ] Update documentation as needed

### Session End
- [ ] Run full test suite
- [ ] Commit changes with proper commit messages (follow commit-message.instructions.md)
- [ ] Update Spec Kit artifacts if specifications changed
- [ ] Document any new testing procedures
- [ ] Clean up temporary files and processes

## Reference Commands & Shortcuts

### Quick Environment Checks
```powershell
# Verify environment status
python --version
uv --version
dumpty --version
specify version
git status
```

### Quick Test Execution
```powershell
# Run specific test categories
python -m pytest tests/unit/ -k "test_core"
python -m pytest tests/integration/ -k "test_api"
python -m pytest tests/e2e/ --headless
```

### Service Management
```powershell
# Start all development services
python scripts/start_dev_services.py

# Stop all development services
python scripts/stop_dev_services.py

# Check service health
curl http://localhost:8000/health
```

## Troubleshooting Common Issues

### Environment Issues
- **Python environment not activated**: Run activation script from `.venv/Scripts/`
- **Package conflicts**: Use `uv pip install --force-reinstall`
- **Dumpty package issues**: Run `dumpty install --force`

### Testing Issues
- **Port conflicts**: Check if services are running on required ports
- **Database connection**: Verify database service is running and accessible
- **Frontend build failures**: Clear node_modules and reinstall

### Spec Kit Issues
- **Agent commands not working**: Ensure VS Code has GitHub Copilot enabled
- **Template errors**: Check `.specify/templates/` for corruption
- **Memory persistence**: Verify `.specify/memory/` files are not corrupted

## Integration with Existing HVECORE Instructions

### Instruction File Hierarchy
This file works alongside existing instruction files:
- **General coding**: `copilot-instructions.md`
- **Python specific**: `python-script.instructions.md`
- **Markdown files**: `markdown.instructions.md`
- **Shell scripts**: `shell.instructions.md`
- **Git workflows**: `git-merge.instructions.md`
- **Commit messages**: `commit-message.instructions.md`

### Azure DevOps Integration
- Follow `ado-*.instructions.md` files for Azure DevOps workflows
- Use `ado-wit-planning.instructions.md` for work item planning
- Reference `ado-create-pull-request.instructions.md` for PR creation

## Persistent Context for GitHub Copilot

### Key Reminders
1. **Always maintain environment consistency** - Use the same Python environment and terminal setup
2. **Follow testing protocols** - Use standard test execution patterns for reliability
3. **Respect Spec Kit workflow** - Don't skip specification and planning phases
4. **Maintain documentation** - Update all relevant documentation with changes
5. **Use structured commits** - Follow established commit message conventions
6. **Monitor service health** - Ensure all required services are running correctly

### Context Preservation
- Current working directory: `C:\Users\pemaynar\HVECORE`
- Python environment: `.venv` (activated via PowerShell script)
- Primary development files: Track changes in key directories
- Active specifications: Monitor `.specify/memory/` for current context
- Testing state: Maintain awareness of last test run results

## Success Metrics

### Development Quality Indicators
- All tests passing before commits
- Code coverage maintaining acceptable levels
- No linting errors in committed code
- Spec Kit artifacts stay synchronized
- Documentation remains current

### Workflow Efficiency Indicators
- Consistent terminal usage patterns
- Reduced setup time between sessions
- Fewer environment-related issues
- Improved collaboration with AI assistant
- Faster issue identification and resolution

---

**Note**: This instruction file should be referenced at the start of each development session and updated as workflows evolve. It serves as the persistent memory for maintaining consistency in co-development with GitHub Copilot.