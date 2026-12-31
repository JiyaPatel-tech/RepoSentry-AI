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

        target_function = "list"
        callers = get_function_callers(db, REPOSITORY_ID, target_function)

        print(f"\n[TEST 1] Callers of '{target_function}': {len(callers)}")

        for call in callers[:10]:
            print(
                f"{call.file_path} | {call.caller_name} -> "
                f"{call.callee_name} | Line {call.line_number}"
            )

        if callers:
            source_function = callers[0].caller_name
            callees = get_function_callees(
                db, REPOSITORY_ID, source_function
            )

            print(f"\n[TEST 2] Callees of '{source_function}': {len(callees)}")

            for call in callees[:10]:
                print(
                    f"{call.file_path} | {call.caller_name} -> "
                    f"{call.callee_name} | Line {call.line_number}"
                )
        else:
            print("\nNo callers found for the selected function.")

        isolated_callers = get_function_callers(
            db, 999999, target_function
        )

        print("\n[TEST 3] Repository isolation")
        print(f"Nonexistent repository results: {len(isolated_callers)}")

        assert len(isolated_callers) == 0

        print("\n========== TEST COMPLETED ==========")

    finally:
        db.close()


if __name__ == "__main__":
    main()
