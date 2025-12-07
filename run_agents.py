#!/usr/bin/env python3
"""
Simple Agent Runner - Generates agent execution commands
This script helps you run Claude Code agents by providing the correct prompts
"""

import os
import sys
from datetime import datetime
from pathlib import Path


def setup_directories():
    """Create output and log directories"""
    Path("output").mkdir(exist_ok=True)
    Path("logs").mkdir(exist_ok=True)


def get_agent_config(agent_name):
    """Get configuration for each agent"""
    configs = {
        "1": {
            "name": "critical-fact-checker",
            "display": "Critical Fact Checker",
            "task": "Run critical fact checking analysis on documents in test1 folder",
            "context": "Process documents in test1 folder (document_1.txt through document_6.txt) and validate against metadata.txt",
            "folder": "test1"
        },
        "2": {
            "name": "drug-side-effect-finder",
            "display": "Drug Side Effect Finder",
            "task": "Search medical documents in test3 for drug side effects",
            "context": "Analyze medical documents in test3 directory using both LLM full-scan and RAG approaches",
            "folder": "test3"
        },
        "3": {
            "name": "batch-document-processor",
            "display": "Batch Document Processor",
            "task": "Process document corpus in test2 folder with batch configuration",
            "context": "Process all documents in test2 folder according to metadata.csv with performance tracking",
            "folder": "test2"
        }
    }
    return configs.get(agent_name)


def display_menu():
    """Display agent selection menu"""
    print("\n" + "="*70)
    print(" "*20 + "CLAUDE CODE AGENT RUNNER")
    print("="*70)
    print("\nSelect an agent to run:")
    print("  1. Critical Fact Checker (test1)")
    print("  2. Drug Side Effect Finder (test3)")
    print("  3. Batch Document Processor (test2)")
    print("  4. Show all agent commands")
    print("  5. Exit")
    print("\n" + "="*70)


def generate_prompt(config):
    """Generate the prompt to send to Claude Code"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"output/{config['name']}_{timestamp}.txt"

    prompt = f"""Please run the {config['name']} agent:

Task: {config['task']}
Context: {config['context']}
Test Folder: {config['folder']}

Save the complete output to: {output_file}
Also log execution details to: logs/{config['name']}_{timestamp}.log"""

    return prompt, output_file


def show_all_commands():
    """Display all agent commands"""
    print("\n" + "="*70)
    print("ALL AGENT COMMANDS")
    print("="*70)

    for i in range(1, 4):
        config = get_agent_config(str(i))
        prompt, output_file = generate_prompt(config)

        print(f"\n{i}. {config['display']}")
        print("-" * 70)
        print(prompt)
        print("-" * 70)


def main():
    """Main program"""
    setup_directories()

    print("\nWelcome to Claude Code Agent Runner!")
    print("This tool helps you run custom agents with proper output management.\n")

    while True:
        display_menu()
        choice = input("\nEnter your choice (1-5): ").strip()

        if choice in ["1", "2", "3"]:
            config = get_agent_config(choice)
            prompt, output_file = generate_prompt(config)

            print("\n" + "="*70)
            print(f"AGENT: {config['display']}")
            print("="*70)
            print("\nCopy and paste the following message to Claude Code:\n")
            print("-" * 70)
            print(prompt)
            print("-" * 70)
            print(f"\nOutput will be saved to: {output_file}")
            print("\nAfter pasting the prompt, Claude Code will execute the agent.")
            print("="*70)

            input("\nPress Enter to continue...")

        elif choice == "4":
            show_all_commands()
            input("\nPress Enter to continue...")

        elif choice == "5":
            print("\nThank you for using Claude Code Agent Runner!")
            break

        else:
            print("\nInvalid choice. Please enter 1-5.")
            input("\nPress Enter to continue...")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nExiting...")
        sys.exit(0)
