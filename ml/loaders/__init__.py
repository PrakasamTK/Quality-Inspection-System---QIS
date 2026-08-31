"""Dataset loaders.

Each loader converts one external dataset into the QIS canonical schema. All
dataset-specific knowledge — column names, units, leakage rules, caveats —
lives in its loader and nowhere else, so adding a plant means adding a file
rather than editing the pipeline.
"""
