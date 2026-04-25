#!/usr/bin/env bash

# Directory to read (default: current directory)
DIR="${1:-.}"

# Find all regular files recursively
find "$DIR" -type f -print0 | while IFS= read -r -d '' file; do
    # Get filename
    filename=$(basename -- "$file")

    # Remove extension (last one)
    name="${filename%.*}"

    # Print result
    echo "$name"
done