from typing import Any

from utils.archive import sanitize_gradle_name


def format_components_info(components: list[dict[str, Any]]) -> str:
    lines = []
    for c in components:
        cid = c.get('id', 'unknown')
        name = c.get('name', 'Unnamed')
        ctype = c.get('componentType', 'SERVICE')
        comment = c.get('comment', '')
        rows = c.get('rows', [])

        row_str = ''
        if rows:
            row_items = []
            for r in rows:
                if isinstance(r, dict):
                    r_name = r.get('name') or r.get('label', '')
                    r_type = r.get('type') or r.get('value', '')
                    row_items.append(f'{r_name}: {r_type}')
                else:
                    row_items.append(str(r))
            row_str = ' | Fields/Methods: ' + ', '.join(row_items)

        lines.append(f'- [{cid}] {name} (type: {ctype}) {comment}{row_str}')

    return '\n'.join(lines) if lines else 'None'


def build_scaffolding_prompt(project_name: str) -> str:
    clean_name = sanitize_gradle_name(project_name)
    return f"""You are generating the root build configuration files for a new Java Gradle project.

Project Name: {clean_name}
Target: Java 21, Gradle build tool.

Generate the essential Gradle build files:
1. "settings.gradle" with rootProject.name = '{clean_name}'
2. "build.gradle" with:
   - plugins: java
   - sourceCompatibility / targetCompatibility = 21
   - repositories: mavenCentral()
   - dependencies: standard core libraries if necessary (e.g., lombok or standard java)
   - tasks.withType(JavaCompile) UTF-8 encoding

Return ONLY a JSON array of objects with "path" and "content" fields. Example:
[
  {{
    "path": "settings.gradle",
    "content": "rootProject.name = '{clean_name}'\\n"
  }},
  {{
    "path": "build.gradle",
    "content": "plugins {{\\n    id 'java'\\n}}\\n\\ngroup = 'com.example'\\nversion = '0.0.1-SNAPSHOT'\\n\\nrepositories {{\\n    mavenCentral()\\n}}\\n\\ndependencies {{\\n}}\\n"
  }}
]
"""


def build_stem_prompt(
    stem_components: list[dict[str, Any]],
    other_components: list[dict[str, Any]],
    stem_id: int,
    total_stems: int,
) -> str:
    stem_info = format_components_info(stem_components)
    other_info = format_components_info(other_components)

    return f"""You are generating Java source files for a software project.

Context:
- Build Tool: Gradle
- Base Package: com.example
- Implementation Step: Stem {stem_id + 1} of {total_stems}

Components to implement now:
{stem_info}

Other related system components (for architectural context and references):
{other_info}

Instructions:
1. Implement clean, robust, compilable Java 21 classes/interfaces corresponding to the components above under "src/main/java/com/example/...".
2. Use proper package statements ("package com.example...").
3. Make sure types match and imports are clean and standard Java.
4. Return ONLY a JSON array of objects with "path" (relative to project root) and "content" fields.

Example output format:
[
  {{
    "path": "src/main/java/com/example/UserService.java",
    "content": "package com.example;\\n\\npublic class UserService {{\\n    public void run() {{}}\\n}}\\n"
  }}
]
"""


def build_fix_prompt(
    build_error: str,
    stem_components: list[dict[str, Any]],
) -> str:
    stem_info = format_components_info(stem_components)

    return f"""The previous build failed with compilation errors. Please fix the Java source code to resolve the errors.

Components in this module:
{stem_info}

Compiler Error Output:
\"\"\"
{build_error}
\"\"\"

Instructions:
1. Analyze the compiler error above carefully.
2. Produce corrected or missing Java source files to resolve all errors.
3. Return ONLY a JSON array of objects with "path" and "content" fields.
"""
