#!/bin/bash

OUTPUT="project_context.txt"
SCRIPT_NAME=$(basename "$0")

# Sprawdź czy jesteśmy w repozytorium git
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Błąd: To nie jest repozytorium Git"
    exit 1
fi

rm -f "$OUTPUT"

echo "--- STRUKTURA PLIKÓW ---" >> "$OUTPUT"

# Struktura plików (tylko te nieignorowane przez git)
git ls-files --cached --others --exclude-standard \
    | grep -v "^$SCRIPT_NAME$" \
    | grep -v "^$OUTPUT$" \
    >> "$OUTPUT"

echo -e "\n--- ZAWARTOŚĆ PLIKÓW ---\n" >> "$OUTPUT"

# Dozwolone rozszerzenia
EXTENSIONS='\.(py|json|ya?ml|toml|txt)$'

git ls-files --cached --others --exclude-standard \
    | grep -E "$EXTENSIONS" \
    | grep -v "^$SCRIPT_NAME$" \
    | grep -v "^$OUTPUT$" \
    | while read -r file; do
        echo "================================================" >> "$OUTPUT"
        echo "PLIK: $file" >> "$OUTPUT"
        echo "================================================" >> "$OUTPUT"
        cat "$file" >> "$OUTPUT"
        echo -e "\n" >> "$OUTPUT"
    done

echo "Gotowe! Plik $OUTPUT został wygenerowany (zgodnie z .gitignore)."
