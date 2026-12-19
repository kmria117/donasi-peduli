class DomainError(Exception): code = 400
class NotFoundError(DomainError): code = 404
class ValidationError(DomainError): code = 422
class ForbiddenError(DomainError): code = 403
class UnauthorizedError(DomainError): code = 401
class BusinessRuleError(DomainError): code = 409
class InsufficientBalanceError(BusinessRuleError): pass
