from __future__ import annotations

from apps.mcp_server.mcp_server.app import (
    ExplainRepoRequest,
    llm_explain_repo,
)

def main():
    try:
        run_id = int(input("Enter run id: ").strip())
    except ValueError:
        print("Invalid run id")
        return

    print("\nGenerating repository summary...\n")

    try:
        result = llm_explain_repo(
            ExplainRepoRequest(
                run_id=run_id,
                top_files=5,
                max_symbols_per_file=12,
                max_total_lines_per_file=180,
                model="llama3.2:1b",
            )
        )

        print("=" * 80)
        print("REPOSITORY ANALYSIS")
        print("=" * 80)
        print(result["analysis"])
        print("=" * 80)

    except Exception as e:
        print(f"\nError: {e}")

if __name__ == "__main__":
    main()