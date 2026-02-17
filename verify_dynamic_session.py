import asyncio
import os
import sys
import uuid

# Add the project root to the python path
sys.path.append(os.getcwd())

from app.models.session import Session as ChatSession
from app.services.database import database_service


async def test_database_service():
    print("Testing Database Service...")

    # 1. Health Check
    is_healthy = await database_service.health_check()
    print(f"Health Check: {'PASSED' if is_healthy else 'FAILED'}")
    if not is_healthy:
        return

    # 2. Create Session
    session_id = str(uuid.uuid4())
    user_id = "test_user_123"
    print(f"Creating session {session_id} for user {user_id}...")

    try:
        session = await database_service.create_session(session_id, user_id, "Test Session")
        print(f"Session Created: {session.id == session_id and session.user_id == user_id}")
    except Exception as e:
        print(f"Session Creation FAILED: {e}")
        return

    # 3. Get Session
    print("Retrieving session...")
    fetched_session = await database_service.get_session(session_id)
    print(f"Session Retrieved: {fetched_session is not None and fetched_session.id == session_id}")

    # 4. Update Session
    print("Updating session name...")
    updated_session = await database_service.update_session_name(session_id, "Updated Session Name")
    print(f"Session Updated: {updated_session.name == 'Updated Session Name'}")

    # 5. Delete Session
    print("Deleting session...")
    deleted = await database_service.delete_session(session_id)
    print(f"Session Deleted: {deleted}")

    # 6. Verify Deletion
    fetched_session_after = await database_service.get_session(session_id)
    print(f"Session Gone: {fetched_session_after is None}")


if __name__ == "__main__":
    asyncio.run(test_database_service())
