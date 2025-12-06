"""
Async Database Configuration for SQLModel Product App
Supports both PostgreSQL (production) and SQLite (development)
"""

from typing import AsyncGenerator, Optional
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import sessionmaker
from sqlmodel import SQLModel, create_engine
from sqlalchemy.pool import StaticPool, NullPool
import os
from contextlib import asynccontextmanager

# ============= CONFIGURATION =============

# Environment variables
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./product_app.db")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
DB_ECHO = os.getenv("DB_ECHO", "false").lower() == "true"  # SQL logging

# ============= DATABASE ENGINE SETUP =============

# Configure connection args based on database type
if "sqlite" in DATABASE_URL:
    # SQLite specific configuration
    connect_args = {
        "check_same_thread": False,
    }
    engine_kwargs = {
        "connect_args": connect_args,
        "poolclass": StaticPool,  # Important for SQLite with async
        "echo": DB_ECHO,
    }
else:
    # PostgreSQL configuration
    engine_kwargs = {
        "poolclass": NullPool if ENVIRONMENT == "testing" else None,
        "pool_size": 5,
        "max_overflow": 10,
        "pool_pre_ping": True,  # Verify connections before using
        "pool_recycle": 3600,  # Recycle connections after 1 hour
        "echo": DB_ECHO,
    }

# Create async engine
async_engine = create_async_engine(
    DATABASE_URL,
    **engine_kwargs
)

# Create async session maker
AsyncSessionLocal = async_sessionmaker(
    async_engine,
    class_=AsyncSession,
    expire_on_commit=False,  # Don't expire objects after commit
    autocommit=False,
    autoflush=False,
)

# ============= DATABASE INITIALIZATION =============

async def init_db() -> None:
    """
    Initialize database tables.
    Creates all tables defined in SQLModel metadata.
    """
    async with async_engine.begin() as conn:
        # Create all tables
        await conn.run_sync(SQLModel.metadata.create_all)
        print("✅ Database tables created successfully")

async def drop_db() -> None:
    """
    Drop all database tables.
    WARNING: This will delete all data!
    """
    async with async_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)
        print("🗑️  Database tables dropped")

async def reset_db() -> None:
    """
    Reset database: drop all tables and recreate them.
    WARNING: This will delete all data!
    """
    await drop_db()
    await init_db()
    print("🔄 Database reset complete")

# ============= SESSION DEPENDENCY =============

async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency for getting async database session.
    
    Usage in FastAPI:
        @app.get("/products/")
        async def get_products(session: AsyncSession = Depends(get_session)):
            result = await session.execute(select(Product))
            return result.scalars().all()
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            raise
        finally:
            await session.close()

# ============= CONTEXT MANAGER =============

@asynccontextmanager
async def get_session_context() -> AsyncGenerator[AsyncSession, None]:
    """
    Context manager for getting async database session.
    
    Usage:
        async with get_session_context() as session:
            result = await session.execute(select(Product))
            products = result.scalars().all()
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

# ============= TRANSACTION HELPERS =============

async def execute_with_retry(
    session: AsyncSession,
    operation,
    max_retries: int = 3
):
    """
    Execute database operation with automatic retry on failure.
    
    Args:
        session: Database session
        operation: Async function to execute
        max_retries: Maximum number of retry attempts
    
    Returns:
        Result of the operation
    
    Example:
        async def create_product(session):
            product = Product(name="Test", price=10.0)
            session.add(product)
            await session.commit()
            return product
        
        result = await execute_with_retry(session, create_product)
    """
    for attempt in range(max_retries):
        try:
            return await operation(session)
        except Exception as e:
            await session.rollback()
            if attempt == max_retries - 1:
                raise
            print(f"Retry attempt {attempt + 1}/{max_retries}: {e}")

# ============= HEALTH CHECK =============

async def check_db_connection() -> bool:
    """
    Check if database connection is working.
    
    Returns:
        bool: True if connection successful, False otherwise
    """
    try:
        async with async_engine.connect() as conn:
            await conn.execute(SQLModel.metadata.tables[list(SQLModel.metadata.tables.keys())[0]].select().limit(1))
        return True
    except Exception as e:
        print(f"Database connection failed: {e}")
        return False

async def get_db_info() -> dict:
    """
    Get database connection information.
    
    Returns:
        dict: Database information
    """
    return {
        "url": DATABASE_URL.split("@")[-1] if "@" in DATABASE_URL else DATABASE_URL,  # Hide credentials
        "driver": async_engine.driver,
        "pool_size": async_engine.pool.size() if hasattr(async_engine.pool, 'size') else "N/A",
        "echo": async_engine.echo,
    }

# ============= PAGINATION HELPER =============

class Pagination:
    """Helper class for paginating query results"""
    
    def __init__(self, page: int = 1, page_size: int = 10):
        self.page = max(1, page)
        self.page_size = min(100, max(1, page_size))  # Max 100 items per page
    
    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size
    
    @property
    def limit(self) -> int:
        return self.page_size
    
    def paginate_response(self, total: int, items: list) -> dict:
        """
        Create paginated response.
        
        Args:
            total: Total number of items
            items: Items for current page
        
        Returns:
            dict: Paginated response with metadata
        """
        total_pages = (total + self.page_size - 1) // self.page_size
        
        return {
            "items": items,
            "pagination": {
                "page": self.page,
                "page_size": self.page_size,
                "total": total,
                "total_pages": total_pages,
                "has_next": self.page < total_pages,
                "has_prev": self.page > 1,
            }
        }

# ============= BULK OPERATIONS =============

async def bulk_create(session: AsyncSession, items: list[SQLModel]) -> list[SQLModel]:
    """
    Bulk create multiple items.
    
    Args:
        session: Database session
        items: List of SQLModel objects to create
    
    Returns:
        list: Created items
    """
    session.add_all(items)
    await session.commit()
    for item in items:
        await session.refresh(item)
    return items

async def bulk_update(session: AsyncSession, items: list[SQLModel]) -> list[SQLModel]:
    """
    Bulk update multiple items.
    
    Args:
        session: Database session
        items: List of SQLModel objects to update
    
    Returns:
        list: Updated items
    """
    for item in items:
        session.add(item)
    await session.commit()
    return items

async def bulk_delete(session: AsyncSession, model, ids: list[int]) -> int:
    """
    Bulk delete items by IDs.
    
    Args:
        session: Database session
        model: SQLModel class
        ids: List of IDs to delete
    
    Returns:
        int: Number of deleted items
    """
    from sqlmodel import select, delete
    
    stmt = delete(model).where(model.id.in_(ids))
    result = await session.execute(stmt)
    await session.commit()
    return result.rowcount

# ============= TESTING UTILITIES =============

async def create_test_db():
    """Create a test database for testing purposes"""
    if ENVIRONMENT != "testing":
        raise RuntimeError("Can only create test database in testing environment")
    
    await init_db()
    print("🧪 Test database created")

async def cleanup_test_db():
    """Clean up test database after tests"""
    if ENVIRONMENT != "testing":
        raise RuntimeError("Can only cleanup test database in testing environment")
    
    await drop_db()
    print("🧹 Test database cleaned up")

# ============= EXPORT =============

__all__ = [
    "async_engine",
    "AsyncSessionLocal",
    "get_session",
    "get_session_context",
    "init_db",
    "drop_db",
    "reset_db",
    "check_db_connection",
    "get_db_info",
    "execute_with_retry",
    "Pagination",
    "bulk_create",
    "bulk_update",
    "bulk_delete",
    "create_test_db",
    "cleanup_test_db",
]

# ============= USAGE EXAMPLES =============

"""
# 1. Initialize database on startup
@app.on_event("startup")
async def startup():
    await init_db()

# 2. Use session dependency in endpoints
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

@app.get("/products/")
async def get_products(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Product))
    products = result.scalars().all()
    return products

# 3. Use context manager
async def some_function():
    async with get_session_context() as session:
        product = Product(name="Test", price=10.0)
        session.add(product)
        # Commit happens automatically on context exit

# 4. Pagination
@app.get("/products/")
async def get_products(
    page: int = 1,
    page_size: int = 10,
    session: AsyncSession = Depends(get_session)
):
    pagination = Pagination(page, page_size)
    
    # Get total count
    count_stmt = select(func.count()).select_from(Product)
    total = await session.scalar(count_stmt)
    
    # Get paginated items
    stmt = select(Product).offset(pagination.offset).limit(pagination.limit)
    result = await session.execute(stmt)
    items = result.scalars().all()
    
    return pagination.paginate_response(total, items)