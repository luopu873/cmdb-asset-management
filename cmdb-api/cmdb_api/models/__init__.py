"""SQLAlchemy ORM models.

All models inherit from ``Base`` defined in ``cmdb_api.core.database``.
"""

from cmdb_api.models.ci import CI, CIType
from cmdb_api.models.relation import Relation
from cmdb_api.models.user import User, Role

__all__ = ["CI", "CIType", "Relation", "User", "Role"]
