
from app.database import SessionLocal
from app.services.call_graph_retrieval import (
    get_function_callers,
    get_function_callees,
)

REPOSITORY_ID = 5


def main():
    db = SessionLocal()

    try:
        print("\n========== CALL GRAPH RETRIEVAL TEST ==========")

        # Test 1: Retrieve callers
        target_function = "list"

        callers = get_function_callers(
            db,
            REPOSITORY_ID,
            target_function,
        )

        print(f"\n[TEST 1] Functions calling '{target_function}'")
        print(f"Total callers: {len(callers)}")

        for call in callers[:10]:
            print(
                f"File: {call.file_path} | "
                f"Caller: {call.caller_name} | "
                f"Callee: {call.callee_name} | "
                f"Line: {call.line_number}"
            )

        # Test 2: Retrieve callees
        if callers:
            source_function = callers[0].caller_name

            callees = get_function_callees(
                db,
                REPOSITORY_ID,
                source_function,
            )

            print(f"\n[TEST 2] Functions called by '{source_function}'")
            print(f"Total callees: {len(callees)}")

            for call in callees[:10]:
                print(
                    f"File: {call.file_path} | "
                    f"Caller: {call.caller_name} | "
                    f"Callee: {call.callee_name} | "
                    f"Line: {call.line_number}"
                )
        else:
            print("\nNo callers found for the selected function.")

        # Test 3: Repository isolation
        isolated_callers = get_function_callers(
            db,
            999999,
            target_function,
        )

        print("\n[TEST 3] Repository isolation")
        print(f"Callers from nonexistent repository: {len(isolated_callers)}")

        print("\n========== TEST COMPLETED ==========")

    finally:
        db.close()


if __name__ == "__main__":
    main()
