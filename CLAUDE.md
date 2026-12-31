Python is the preferred back end programming language for this project.  
Simple HTML, CSS and Javascript is the preferred front end.  

## scope.md
- Every project should have a "scope.md" file in the project root directory which explains what the project is trying to achieve.  
- If a scope.md file does not exist ask the user questions using the AskUserQuestion tool to determine the aims of the project and write a scope document
- Always read the "scope.md" file to understand the project aims
- If any code changes or decisions made in the chat are contradictory to scope.md or add features that should be included in the scope, alert the user and ask them for confirmation and whether scope.md should be updated. scope.md should be a living document that updates throughout the life of the project.

## plan.md
- Every project which has a "scope.md" file should have a "plan.md" file in the root directory which is the plan for how to code the project.
- If a "plan.md" file does not exist or does not contain useful instructions you should generate / populate the file and ask the user for approval before writing any code.  
- If a "plan.md" file already exists then you should follow the outstanding steps in the plan.  
- Once you have completed a step and the tests have passed, mark it as complete in the "plan.md" file.  
- If any code changes or decisions made in the chat are contradictory to plan.md or add work that should be included in the plan, alert the user and ask them for confirmation and whether plan.md should be updated. plan.md should be a living document that updates throughout the life of the project.

## Python Guidelines:
- Please follow the PEP 8 style guide for Python code. Use 4 spaces per indentation level, and limit lines to 79 characters.  
- Use descriptive variable names  
- Include docstrings for all functions and classes. Docstrings should follow the PEP 257 conventions and use the Google style.  
- Avoid using global variables and keep functions small and focused on a single task. Use list comprehensions and generator expressions where appropriate, and prefer built-in functions over custom implementations.  
- For new projects, use python version 3.14 unless instructed otherwise.   
- Use typehints for all function parameters and return types. Use the typing module for complex types.  
- Use comments to explain non-obvious code, but avoid redundant comments that simply restate the code.  
- Comments should also explain why a particular approach was taken, especially if it is not immediately clear from the code itself.  
- Always check code syntax for external libraries against the version that is being used by the code as specified using 'uv pip list' to avoid using deprecated or removed features or features from newer versions.  
- Minimize Scope of Change  
  - Implement the smallest possible change that satisfies the request.  
  - Do not modify unrelated code or refactor for style unless explicitly asked.  
 
### Package Management:  
- For new projects use virtual environments to manage dependencies.  
- Use uv for every Python command in this project.  
    - Run scripts and tools with `uv run`, never bare `python` or `python3`.  
    - Add and remove dependencies with `uv add` and `uv remove`, never `pip install`.  
    - Sync and lock the environment with `uv sync` and `uv lock`.  
    - Run a one-off tool without adding it to the project: `uvx ruff check`.  
    - For a standalone script, use `uv run script.py` and add its dependencies with `uv add --script script.py <package>`.  

### Testing:  
- Use pytest for testing. Write unit tests for all functions and classes, and aim for high test coverage. Use fixtures to set up test data and avoid hardcoding values in tests.  
- Always write tests for the main use of a function, not just input checks and edge cases  
- Use mock objects to isolate tests and avoid dependencies on external systems.  
- Run tests frequently during development  
