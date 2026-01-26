#!/usr/bin/env python3
"""
LangChain Assignment Generator
Simple CLI entry point for generating assignments.
"""

import asyncio
import os
import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).resolve().parent / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from langchain_openai import ChatOpenAI
from models.assignment import AssignmentSpec, AssignmentStatus
from chains.assignment import (
    build_assignment_input_collector_chain,
    build_assignment_outline_chain,
    build_assignment_outline_editor_chain,
    build_assignment_pipeline,
)
from chains import build_shared_llm
from cli import format_spec_summary, format_outline


async def generate_assignment_interactive():
    """Interactive CLI to collect assignment info and generate document."""
    print("=" * 70)
    print("Assignment Generator - Interactive Mode")
    print("=" * 70)
    print()

    # Initialize LLM
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("Error: OPENAI_API_KEY environment variable not set")
        sys.exit(1)

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.1)
    shared_llm = build_shared_llm(llm)

    # Create assignment spec
    assignment_spec = AssignmentSpec()

    # Build input collector chain
    collector_chain = build_assignment_input_collector_chain(shared_llm)

    print("Let's collect information about your assignment.")
    print("Type 'done' or 'generate' when you're ready to generate.\n")

    # Collect input interactively
    while assignment_spec.status != AssignmentStatus.READY:
        user_input = input("You: ").strip()

        if user_input.lower() in ["done", "generate", "go", "ready"]:
            # Check if we have minimum required fields
            if (
                assignment_spec.assignment_type
                and assignment_spec.description
                and (assignment_spec.length_words or assignment_spec.length_pages)
                and assignment_spec.format_style
            ):
                assignment_spec.status = AssignmentStatus.READY
                break
            else:
                print("\nPlease provide at least:")
                print("- Assignment type (essay, report, etc.)")
                print("- Description/prompt")
                print("- Length (words or pages)")
                print("- Format style (APA, MLA, IEEE, etc.)")
                print()
                continue

        if not user_input:
            continue

        # Process user input
        try:
            output = await collector_chain.ainvoke(
                {
                    "user_message": user_input,
                    "assignment_spec": assignment_spec,
                }
            )

            assignment_spec = output.assignment_spec
            print(f"\nAssistant: {output.assistant_message}\n")

            if output.is_complete:
                assignment_spec.status = AssignmentStatus.READY
                break

        except Exception as e:
            print(f"\nError: {e}\n")
            continue

    # Show final spec
    print("\n" + "=" * 70)
    print("Assignment Specification")
    print("=" * 70)
    print(format_spec_summary(assignment_spec))
    print()

    # Generate outline
    print("Generating outline...")
    outline_chain = build_assignment_outline_chain(shared_llm)
    outline = outline_chain.invoke(assignment_spec)

    print("\n" + format_outline(outline))
    print()

    # Outline editing phase
    print("You can ask me to modify the outline (e.g. add a section, change a title, adjust word counts).")
    print("Type 'show outline' to view it again, or 'done' / 'generate' / 'ready' when satisfied.\n")
    outline_editor_chain = build_assignment_outline_editor_chain(shared_llm)

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ["done", "generate", "go", "ready"]:
            break
        if not user_input:
            continue
        if user_input.lower() in ["show", "show outline", "outline"]:
            print("\n" + format_outline(outline) + "\n")
            continue
        try:
            editor_output = await outline_editor_chain.ainvoke(
                {"outline": outline, "user_message": user_input}
            )
            outline = editor_output.outline
            print(f"\nAssistant: {editor_output.assistant_message}\n")
            print(format_outline(outline))
            print()
        except Exception as e:
            print(f"\nError: {e}\n")
            continue

    # Generate assignment
    print("\nGenerating assignment document...")
    pipeline = build_assignment_pipeline(shared_llm)

    try:
        result = await pipeline(
            assignment_spec,
            outline=outline,
            courseplan_analysis=assignment_spec.description or "",
            user_responses="",
            corpus_texts=None,
            output_filename="assignment.docx",
        )

        print(f"\n✓ Assignment generated successfully!")
        print(f"  Location: {result.doc_path}")
        if result.uniqueness:
            print(f"  Uniqueness score: {result.uniqueness.score:.2f}")

    except Exception as e:
        print(f"\n✗ Error generating assignment: {e}")
        import traceback

        traceback.print_exc()


def main():
    """Main entry point."""
    if len(sys.argv) > 1 and sys.argv[1] == "--help":
        print("Assignment Generator")
        print("\nUsage:")
        print("  python main.py              # Interactive mode")
        print("\nEnvironment variables:")
        print("  OPENAI_API_KEY             # Required: OpenAI API key")
        sys.exit(0)

    try:
        asyncio.run(generate_assignment_interactive())
    except KeyboardInterrupt:
        print("\n\nCancelled by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\nFatal error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
