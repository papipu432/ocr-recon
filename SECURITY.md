# Security Policy

## Data Protection

### Encryption
- **In Transit**: TLS 1.3 for all API communications
- **At Rest**: AES-256 encryption for sensitive data
- **Database**: Encrypted connections (SSL/TLS)

### Access Control
- Role-based access control (RBAC)
- Principle of least privilege
- Audit logging for all operations

## Input Validation

- All inputs validated via Pydantic schemas
- File type checking on uploads
- Size limits enforced
- SQL injection prevention (parameterized queries)

## File Upload Security

```python
# Allowed file types
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}

# Size limits
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

# Virus scanning (recommended)
# Integrate with ClamAV or similar
```

## API Security

- Rate limiting on all endpoints
- CORS configuration for web clients
- JWT authentication (planned)
- API key rotation policy

## Database Security

- Parameterized queries only
- No raw SQL with user input
- Regular backups with encryption
- Connection pooling with limits

## Audit Logging

All actions logged:
- User identification
- Timestamp
- Action performed
- Resource affected
- IP address

## Compliance

- Indonesian tax regulation compliance
- Data retention policies (10 years)
- Right to audit support

## Vulnerability Reporting

Report security issues to: security@example.com

Response time: Within 48 hours
