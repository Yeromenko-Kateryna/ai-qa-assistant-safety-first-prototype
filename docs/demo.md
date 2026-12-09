# Mock Demo Guide

This document describes how to execute and verify the AI QA Assistant mock demo.

## Overview

The mock demo renders committed synthetic report data, demonstrates the report layout and selected field omissions, and checks its final Markdown for a byte limit and specific patterns.

## Running the Mock Demo

From the repository root, use a Python environment with the project dependencies already available.

```bash
python -m app.local_demo --mock
```

- **Selector Flag**: The `--mock` flag selects the committed report. It takes no payload.
- **Unsupported Inputs**: Command parameters such as `--input`, `--mock-json`, file payloads, or environment variable injections are not supported.
- **Offline Presentation**: The mock route needs no network access or Gemini credentials.
- **Preflight Check**: Running without the `--mock` flag is unsupported and returns a safe notice explaining that real-mode is disabled.

## Demo Output Details

When running in mock mode, the output is formatted as follows:

- **Mock Output Label**: The top of the output is visibly prefixed with:
  ```text
  [DEMO / MOCK OUTPUT]
  ```
- **Frozen MVP Scope Visible Fields**:
  - **Summary**: The committed synthetic summary.
  - **Requirements**: A bulleted list of requirement descriptions, categorized by category type (e.g., `[FUNCTIONAL]`, `[NON_FUNCTIONAL]`).
  - **Acceptance Criteria**: A list of criteria text associated with the requirements.

- **Fields omitted from the mock report**:
  - **Internal Database IDs**: No entity IDs (e.g., requirement identifiers or criteria identifiers) are displayed.
  - **Provenance Maps**: No origin enums, transformation enums, or parent/derived relations are printed.
  - **Source/Derived Segment Lists**: The renderer omits the structured reference lists.
  - **System Rationales**: Internal reasoning and rationales for proposed criteria are excluded.
  - **Diagnostics/Payloads**: No raw API payloads, prompts, drafts, stack traces, or exception messages are printed.
