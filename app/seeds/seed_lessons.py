from app.extensions import db
from app.models.language import Language
from app.models.learning import Lesson
from app.models.problem import Problem


LESSONS_DATA = [
    {
        "module_number": 1,
        "slug": "introduction-to-python",
        "title": "Introduction to Python",
        "summary": "Write your first Python programs, understand print(), input(), and clean indentation.",
        "linked_problem_slug": "even-or-odd",
        "explanation_markdown": (
            "Python is a readable, high-level programming language built for clarity and rapid problem solving.\n\n"
            "In competitive coding and real software projects, Python programs read standard input using `input()`, "
            "process values cleanly, and write results to standard output using `print()`.\n\n"
            "Unlike languages that rely on curly braces `{}`, Python groups code blocks using consistent indentation (4 spaces)."
        ),
        "examples": [
            {
                "title": "Printing and formatting output",
                "code": "name = 'Codexing'\nprint('Welcome to', name)",
                "output": "Welcome to Codexing",
                "note": "print() separates multiple arguments with a space by default.",
            },
            {
                "title": "Reading input and converting to int",
                "code": "# Simulated example\nx = int('42')\nprint(x * 2)",
                "output": "84",
                "note": "input() always returns a string (str), so wrap it in int() for arithmetic.",
            },
        ],
        "breakdown": [
            {"step": "1. Statements run top-to-bottom", "detail": "Python executes each line sequentially unless directed by conditionals or loops."},
            {"step": "2. Indentation defines scope", "detail": "Always indent blocks consistently using 4 spaces."},
            {"step": "3. Comments start with #", "detail": "Use comments to clarify non-obvious logic."},
        ],
        "common_mistakes": [
            {"mistake": "Forgetting to convert input() to int()", "fix": "Use int(input()) before doing math, otherwise '5' + '3' gives '53'."},
            {"mistake": "Mixing tabs and spaces", "fix": "Stick strictly to 4 spaces per indentation level."},
        ],
        "quiz": [
            {
                "question": "What data type does Python's input() function always return?",
                "options": ["int", "str", "float", "bool"],
                "correct_index": 1,
                "explanation": "input() always reads text as a string (str), even when the user types digits.",
            },
            {
                "question": "How does Python define code blocks?",
                "options": ["Curly braces {}", "Semicolons ;", "Indentation", "Square brackets []"],
                "correct_index": 2,
                "explanation": "Python uses consistent leading whitespace (indentation) to delimit blocks.",
            },
        ],
        "practice_prompt": "Print the exact text `Hello, Codexing!` followed by the sum of `15 + 27` on the next line.",
        "practice_starter_code": "# Print 'Hello, Codexing!' on line 1 and 15 + 27 on line 2\nprint('Hello, Codexing!')\n",
        "practice_expected_output": "Hello, Codexing!\n42",
    },
    {
        "module_number": 2,
        "slug": "variables-and-data-types",
        "title": "Variables and Data Types",
        "summary": "Master integers, floats, strings, booleans, dynamic typing, and type conversion.",
        "linked_problem_slug": "temperature-converter",
        "explanation_markdown": (
            "Variables store references to values in memory. In Python, you do not declare types explicitly—types are inferred from the assigned value.\n\n"
            "Core built-in types:\n"
            "- `int`: Whole numbers of arbitrary size (`-10`, `0`, `10**18`)\n"
            "- `float`: Floating-point decimals (`3.14`, `-0.5`)\n"
            "- `str`: Immutable Unicode text (`'hello'`)\n"
            "- `bool`: Truth values (`True` or `False`)"
        ),
        "examples": [
            {
                "title": "Inspecting and converting types",
                "code": "count = 5\nprice = 19.5\ntotal = count * price\nprint(type(total).__name__, total)",
                "output": "float 97.5",
                "note": "Multiplying int and float promotes the result to float.",
            }
        ],
        "breakdown": [
            {"step": "1. Meaningful names", "detail": "Use snake_case like `student_score` instead of vague single letters where clarity matters."},
            {"step": "2. Explicit casting", "detail": "Use `int()`, `float()`, `str()`, and `bool()` to convert cleanly."},
        ],
        "common_mistakes": [
            {"mistake": "Using reserved keywords as variable names", "fix": "Avoid naming variables `list`, `sum`, `max`, or `str` since they shadow built-ins."},
        ],
        "quiz": [
            {
                "question": "What is the result of `int('7') + float('2.5')`?",
                "options": ["'72.5'", "9.5", "9", "TypeError"],
                "correct_index": 1,
                "explanation": "7 (int) + 2.5 (float) evaluates to 9.5 (float).",
            },
        ],
        "practice_prompt": "Create `a = 12` and `b = 5`, then print their integer floor division and floating-point division separated by a space.",
        "practice_starter_code": "a = 12\nb = 5\n# Print floor division and true division separated by a space\n",
        "practice_expected_output": "2 2.4",
    },
    {
        "module_number": 3,
        "slug": "operators",
        "title": "Operators",
        "summary": "Use arithmetic, comparison, logical, assignment, and modulo operators effectively.",
        "linked_problem_slug": "even-or-odd",
        "explanation_markdown": (
            "Operators let you compute values and evaluate conditions.\n\n"
            "Key operators in coding challenges:\n"
            "- Arithmetic: `+`, `-`, `*`, `/` (float div), `//` (floor div), `%` (modulo remainder), `**` (exponent)\n"
            "- Comparison: `==`, `!=`, `<`, `<=`, `>`, `>=`\n"
            "- Logical: `and`, `or`, `not`"
        ),
        "examples": [
            {
                "title": "Modulo and exponentiation",
                "code": "n = 29\nprint('Last digit:', n % 10)\nprint('2^10:', 2 ** 10)",
                "output": "Last digit: 9\n2^10: 1024",
                "note": "n % 10 extracts the last decimal digit; n // 10 drops it.",
            }
        ],
        "breakdown": [
            {"step": "1. Precedence", "detail": "`**` binds tightest, followed by `* / // %`, then `+ -`, then comparisons, then `not`, `and`, `or`."},
            {"step": "2. Modulo power", "detail": "Use `% 2 == 0` for parity checks and `% 10` for digit extraction."},
        ],
        "common_mistakes": [
            {"mistake": "Using `=` instead of `==` in comparisons", "fix": "`=` assigns a value; `==` tests equality."},
            {"mistake": "Using `/` when integer division is required", "fix": "Use `//` when you want an integer quotient."},
        ],
        "quiz": [
            {
                "question": "What does `17 % 5` evaluate to?",
                "options": ["3", "2", "3.4", "12"],
                "correct_index": 1,
                "explanation": "17 divided by 5 is 3 with a remainder of 2.",
            },
        ],
        "practice_prompt": "Compute the last digit of `4839` and `3 ** 4` and print them on one line separated by a space.",
        "practice_starter_code": "num = 4839\n# Print last digit and 3**4\n",
        "practice_expected_output": "9 81",
    },
    {
        "module_number": 4,
        "slug": "conditional-statements",
        "title": "Conditional Statements",
        "summary": "Write clean decision logic using if, elif, else, and chained comparisons.",
        "linked_problem_slug": "leap-year-checker",
        "explanation_markdown": (
            "Conditionals branch execution based on boolean expressions.\n\n"
            "Python supports clean chained comparisons such as `10 <= x <= 20`, making range checks concise and readable."
        ),
        "examples": [
            {
                "title": "Grading tiers with if / elif / else",
                "code": "score = 84\nif score >= 90:\n    print('A')\nelif score >= 80:\n    print('B')\nelse:\n    print('C')",
                "output": "B",
                "note": "Only the first matching branch executes.",
            }
        ],
        "breakdown": [
            {"step": "1. Guard clauses first", "detail": "Handle edge cases or early exits at the top to avoid deep nesting."},
            {"step": "2. Order matters", "detail": "Place stricter conditions before broader ones in `elif` chains."},
        ],
        "common_mistakes": [
            {"mistake": "Checking `x == 1 or 2`", "fix": "Write `x == 1 or x == 2` or `x in (1, 2)` because `2` alone is always truthy."},
        ],
        "quiz": [
            {
                "question": "Which expression correctly checks if `x` is between 1 and 10 inclusive?",
                "options": ["1 <= x <= 10", "1 <= x or x <= 10", "x in (1, 10)", "1 < x < 10"],
                "correct_index": 0,
                "explanation": "Python supports chained comparisons: `1 <= x <= 10`.",
            },
        ],
        "practice_prompt": "Given `temp = 28`, print `'Hot'` if `temp >= 30`, `'Warm'` if `20 <= temp < 30`, else `'Cool'`.",
        "practice_starter_code": "temp = 28\n# Write your conditional logic\n",
        "practice_expected_output": "Warm",
    },
    {
        "module_number": 5,
        "slug": "loops",
        "title": "Loops",
        "summary": "Iterate cleanly with for loops, range(), while loops, break, and continue.",
        "linked_problem_slug": "fizzbuzz-sequence",
        "explanation_markdown": (
            "Loops repeat operations without duplicating code.\n\n"
            "- `for i in range(start, stop, step)` iterates over integer sequences (`stop` is exclusive).\n"
            "- `while condition:` repeats as long as a condition holds true."
        ),
        "examples": [
            {
                "title": "Sum of numbers 1 to 5",
                "code": "total = 0\nfor i in range(1, 6):\n    total += i\nprint(total)",
                "output": "15",
                "note": "range(1, 6) yields 1, 2, 3, 4, 5.",
            }
        ],
        "breakdown": [
            {"step": "1. Choose for vs while", "detail": "Use `for` when iterating known collections/ranges; use `while` when stopping depends on dynamic state."},
            {"step": "2. Avoid infinite loops", "detail": "Ensure every `while` loop advances toward a terminating condition."},
        ],
        "common_mistakes": [
            {"mistake": "Off-by-one error in range(1, n)", "fix": "Use `range(1, n + 1)` when `n` should be included."},
        ],
        "quiz": [
            {
                "question": "What numbers does `list(range(2, 9, 3))` produce?",
                "options": ["[2, 5, 8]", "[2, 5, 8, 9]", "[3, 6, 9]", "[2, 4, 6, 8]"],
                "correct_index": 0,
                "explanation": "Starting at 2 and stepping by 3 while < 9 gives 2, 5, 8.",
            },
        ],
        "practice_prompt": "Use a loop to print the sum of all even numbers from 1 to 10 inclusive.",
        "practice_starter_code": "total = 0\n# Sum even numbers from 1 to 10 inclusive\nprint(total)\n",
        "practice_expected_output": "30",
    },
    {
        "module_number": 6,
        "slug": "number-programs",
        "title": "Number Programs",
        "summary": "Solve classic digit extraction, prime checking, palindrome, and Armstrong number logic.",
        "linked_problem_slug": "prime-number",
        "explanation_markdown": (
            "Number problems teach algorithmic precision using `% 10` (extract last digit), `// 10` (remove last digit), and divisor bounds (`sqrt(n)`).\n\n"
            "When checking primality, testing divisors only up to `int(n ** 0.5)` reduces complexity from O(N) to O(sqrt(N))."
        ),
        "examples": [
            {
                "title": "Reversing digits mathematically",
                "code": "n = 1234\nrev = 0\nwhile n > 0:\n    rev = rev * 10 + (n % 10)\n    n //= 10\nprint(rev)",
                "output": "4321",
                "note": "Works cleanly for any non-negative integer.",
            }
        ],
        "breakdown": [
            {"step": "1. Copy original value", "detail": "For palindrome or Armstrong checks, preserve `orig = n` before mutating `n` in the loop."},
            {"step": "2. Edge cases", "detail": "Always check `0`, `1`, and negative inputs explicitly."},
        ],
        "common_mistakes": [
            {"mistake": "Treating 1 as a prime number", "fix": "By definition, primes are integers > 1 with exactly two distinct divisors."},
        ],
        "quiz": [
            {
                "question": "To test if `n = 97` is prime, up to which integer divisor do you need to check?",
                "options": ["96", "48", "9", "97"],
                "correct_index": 2,
                "explanation": "Checking divisors up to floor(sqrt(97)) = 9 is sufficient.",
            },
        ],
        "practice_prompt": "Calculate and print the sum of digits of `5829` using a `while` loop.",
        "practice_starter_code": "n = 5829\ns = 0\n# Compute sum of digits\nprint(s)\n",
        "practice_expected_output": "24",
    },
    {
        "module_number": 7,
        "slug": "pattern-programming",
        "title": "Pattern Programming",
        "summary": "Build nested-loop reasoning for grids, triangles, numbers, and centered pyramids.",
        "linked_problem_slug": "pyramid-pattern",
        "explanation_markdown": (
            "Pattern problems strengthen your command of nested loops: an outer loop controls rows, while inner logic computes leading spaces and repeated symbols.\n\n"
            "In Python, string multiplication like `'*' * k` or `' ' * spaces` makes pattern generation remarkably clean."
        ),
        "examples": [
            {
                "title": "Right triangle of stars (n = 3)",
                "code": "for i in range(1, 4):\n    print('*' * i)",
                "output": "*\n**\n***",
                "note": "Row i contains i stars.",
            }
        ],
        "breakdown": [
            {"step": "1. Map row index to counts", "detail": "Write down the formula for spaces and characters in row `i` before coding."},
            {"step": "2. Avoid trailing spaces", "detail": "Match expected whitespace cleanly so automated judges accept your output."},
        ],
        "common_mistakes": [
            {"mistake": "Printing an extra space at the end of every line", "fix": "Use `' '.join(...)` or print exact star counts without trailing spaces."},
        ],
        "quiz": [
            {
                "question": "In a centered pyramid of height `n = 4`, how many stars are in row `i` (1-indexed)?",
                "options": ["i", "2 * i", "2 * i - 1", "n - i"],
                "correct_index": 2,
                "explanation": "Row 1 has 1 star, row 2 has 3, row 3 has 5, row 4 has 7 -> 2*i - 1.",
            },
        ],
        "practice_prompt": "Print a 3-row right triangle using `#`: row 1 has `#`, row 2 has `##`, row 3 has `###`.",
        "practice_starter_code": "for i in range(1, 4):\n    pass\n",
        "practice_expected_output": "#\n##\n###",
    },
    {
        "module_number": 8,
        "slug": "lists-and-arrays",
        "title": "Lists and Arrays",
        "summary": "Work with Python lists, slicing, list comprehensions, and in-place scans.",
        "linked_problem_slug": "find-second-largest-element",
        "explanation_markdown": (
            "Python lists are dynamic arrays supporting O(1) indexed access, slicing (`arr[::-1]`), and `append()`.\n\n"
            "In coding challenges, you often read a line of space-separated integers with:\n"
            "`arr = list(map(int, input().split()))`"
        ),
        "examples": [
            {
                "title": "Reading and slicing a list",
                "code": "arr = [10, 20, 30, 40]\nprint(arr[1:3], arr[::-1])",
                "output": "[20, 30] [40, 30, 20, 10]",
                "note": "Slicing creates a new shallow copy without modifying arr.",
            }
        ],
        "breakdown": [
            {"step": "1. Single-pass scans", "detail": "Track running min, max, or second largest in O(N) time instead of sorting unnecessarily."},
            {"step": "2. Avoid mutating while iterating", "detail": "Build a new list or iterate backwards if deleting items."},
        ],
        "common_mistakes": [
            {"mistake": "Writing `b = a` expecting a separate copy", "fix": "Use `b = a.copy()` or `b = a[:]` so mutating `b` does not mutate `a`."},
        ],
        "quiz": [
            {
                "question": "What is the time complexity of accessing `arr[k]` in a Python list?",
                "options": ["O(1)", "O(log N)", "O(N)", "O(N log N)"],
                "correct_index": 0,
                "explanation": "Python lists are contiguous arrays of object references, giving O(1) random access.",
            },
        ],
        "practice_prompt": "Given `nums = [3, 8, 2, 10, 5]`, print the sum of elements at even indices (0, 2, 4).",
        "practice_starter_code": "nums = [3, 8, 2, 10, 5]\n# Print sum of elements at even indices\n",
        "practice_expected_output": "10",
    },
    {
        "module_number": 9,
        "slug": "strings",
        "title": "Strings",
        "summary": "Manipulate immutable strings, normalize case, count frequencies, and reverse text.",
        "linked_problem_slug": "anagram-checker",
        "explanation_markdown": (
            "Strings in Python are immutable sequences of characters.\n\n"
            "Useful string methods: `.strip()`, `.lower()`, `.split()`, `.join()`, `.isalpha()`, and `.isdigit()`."
        ),
        "examples": [
            {
                "title": "Case-insensitive palindrome check",
                "code": "s = 'RaceCar'.lower()\nprint(s == s[::-1])",
                "output": "True",
                "note": "s[::-1] reverses the string cleanly in O(N) time.",
            }
        ],
        "breakdown": [
            {"step": "1. Immutability matters", "detail": "Accumulating characters with `''.join(parts)` is O(N), whereas repeated `s += ch` inside huge loops can be slower."},
            {"step": "2. Normalize before comparing", "detail": "Strip whitespace or convert `.lower()` when case-insensitive matching is needed."},
        ],
        "common_mistakes": [
            {"mistake": "Trying `s[0] = 'A'`", "fix": "Strings are immutable; construct a new string like `'A' + s[1:]`."},
        ],
        "quiz": [
            {
                "question": "Which method joins a list of words `['code', 'crew']` with a hyphen?",
                "options": ["words.join('-')", "'-'.join(words)", "join('-', words)", "words + '-'"],
                "correct_index": 1,
                "explanation": "In Python, the separator string calls `.join(iterable)`.",
            },
        ],
        "practice_prompt": "Count how many vowels (`a, e, i, o, u`, case-insensitive) appear in `'Codexing Platform'` and print the count.",
        "practice_starter_code": "text = 'Codexing Platform'\n# Count vowels\n",
        "practice_expected_output": "5",
    },
    {
        "module_number": 10,
        "slug": "functions",
        "title": "Functions",
        "summary": "Write modular, testable functions with parameters, return values, and docstrings.",
        "linked_problem_slug": "perfect-number",
        "explanation_markdown": (
            "Functions break complex problems into small, reusable units.\n\n"
            "Always prefer `return`ing values from helper functions rather than printing inside helpers—keep I/O at the boundary (`main()`)."
        ),
        "examples": [
            {
                "title": "Pure helper function",
                "code": "def is_even(n):\n    return n % 2 == 0\n\nprint(is_even(14))",
                "output": "True",
                "note": "Returning a boolean makes the helper reusable everywhere.",
            }
        ],
        "breakdown": [
            {"step": "1. Single responsibility", "detail": "One function should perform one well-defined calculation."},
            {"step": "2. Avoid mutable default arguments", "detail": "Use `items=None` instead of `items=[]` in function signatures."},
        ],
        "common_mistakes": [
            {"mistake": "Forgetting `return` and getting `None`", "fix": "Verify every execution path returns a value when expected."},
        ],
        "quiz": [
            {
                "question": "What does a Python function return if it finishes without a `return` statement?",
                "options": ["0", "False", "None", "Empty string"],
                "correct_index": 2,
                "explanation": "Functions without an explicit return value implicitly return `None`.",
            },
        ],
        "practice_prompt": "Define `def square_sum(a, b):` returning `a*a + b*b`, then print `square_sum(3, 4)`.",
        "practice_starter_code": "def square_sum(a, b):\n    pass\n\nprint(square_sum(3, 4))\n",
        "practice_expected_output": "25",
    },
    {
        "module_number": 11,
        "slug": "recursion",
        "title": "Recursion",
        "summary": "Solve problems by reducing them to smaller subproblems with clear base cases.",
        "linked_problem_slug": "factorial-using-recursion",
        "explanation_markdown": (
            "Recursion occurs when a function calls itself on a smaller subproblem.\n\n"
            "Every valid recursive function requires:\n"
            "1. A **base case** that stops recursion.\n"
            "2. A **recursive step** that moves strictly closer to the base case."
        ),
        "examples": [
            {
                "title": "Recursive factorial",
                "code": "def fact(n):\n    if n <= 1:\n        return 1\n    return n * fact(n - 1)\n\nprint(fact(5))",
                "output": "120",
                "note": "Python's default recursion limit is ~1000 frames.",
            }
        ],
        "breakdown": [
            {"step": "1. Identify the smallest input", "detail": "Write the base case first (e.g., `n == 0` or `n == 1`)."},
            {"step": "2. Trust the recursive call", "detail": "Assume `f(n - 1)` returns the right answer and combine it."},
        ],
        "common_mistakes": [
            {"mistake": "Missing base case causing RecursionError", "fix": "Ensure every recursive branch shrinks the input toward the base condition."},
        ],
        "quiz": [
            {
                "question": "What happens if a recursive function lacks a reachable base case?",
                "options": ["Returns None", "Infinite loop with no error", "Raises RecursionError", "Returns 0"],
                "correct_index": 2,
                "explanation": "Python raises `RecursionError` once the call stack exceeds its maximum depth.",
            },
        ],
        "practice_prompt": "Write a recursive function `sum_to_n(n)` that returns `1 + 2 + ... + n` and print `sum_to_n(6)`.",
        "practice_starter_code": "def sum_to_n(n):\n    pass\n\nprint(sum_to_n(6))\n",
        "practice_expected_output": "21",
    },
    {
        "module_number": 12,
        "slug": "searching-and-sorting",
        "title": "Searching and Sorting",
        "summary": "Compare O(N) linear search vs O(log N) binary search and apply sorting effectively.",
        "linked_problem_slug": "binary-search",
        "explanation_markdown": (
            "Linear search inspects items sequentially in O(N) time and works on unsorted lists.\n\n"
            "Binary search requires a **sorted** array and halves the search interval each step, running in O(log N) time."
        ),
        "examples": [
            {
                "title": "Binary search template",
                "code": "arr = [2, 5, 8, 12, 16]\ntarget = 12\nlo, hi = 0, len(arr) - 1\nans = -1\nwhile lo <= hi:\n    mid = (lo + hi) // 2\n    if arr[mid] == target:\n        ans = mid\n        break\n    elif arr[mid] < target:\n        lo = mid + 1\n    else:\n        hi = mid - 1\nprint(ans)",
                "output": "3",
                "note": "Returns index 3 in just 2 comparisons.",
            }
        ],
        "breakdown": [
            {"step": "1. Verify sorted precondition", "detail": "Binary search only works on monotonic/sorted data."},
            {"step": "2. Loop invariant", "detail": "Use `while lo <= hi:` with `lo = mid + 1` and `hi = mid - 1` so intervals strictly shrink."},
        ],
        "common_mistakes": [
            {"mistake": "Setting `lo = mid` instead of `lo = mid + 1`", "fix": "Always advance past `mid` when `arr[mid]` was already checked to avoid infinite loops."},
        ],
        "quiz": [
            {
                "question": "In the worst case, how many comparisons does binary search need on a sorted array of 1,024 elements?",
                "options": ["About 10", "About 512", "About 100", "1,024"],
                "correct_index": 0,
                "explanation": "log2(1024) = 10, so binary search finishes in ~10–11 steps.",
            },
        ],
        "practice_prompt": "Find and print the index of `19` in `[4, 7, 11, 19, 25, 30]` using binary search.",
        "practice_starter_code": "arr = [4, 7, 11, 19, 25, 30]\ntarget = 19\n# Implement binary search and print index\n",
        "practice_expected_output": "3",
    },
    {
        "module_number": 13,
        "slug": "dictionaries-and-sets",
        "title": "Dictionaries and Sets",
        "summary": "Achieve O(1) average lookup using hash maps (dict) and unique collections (set).",
        "linked_problem_slug": "two-sum",
        "explanation_markdown": (
            "Dictionaries (`dict`) map unique keys to values with O(1) average lookup time—essential for frequency counting and Two Sum.\n\n"
            "Sets (`set`) store unique elements and answer membership queries (`x in seen`) in O(1) average time."
        ),
        "examples": [
            {
                "title": "Counting character frequencies",
                "code": "freq = {}\nfor ch in 'banana':\n    freq[ch] = freq.get(ch, 0) + 1\nprint(freq['a'], freq['n'])",
                "output": "3 2",
                "note": "dict.get(key, 0) prevents KeyError on first occurrence.",
            }
        ],
        "breakdown": [
            {"step": "1. Replace nested O(N^2) scans", "detail": "Store previously seen numbers/indices in a dict or set to solve in O(N)."},
            {"step": "2. Membership speed", "detail": "`x in my_set` is O(1) average vs O(N) for `x in my_list`."},
        ],
        "common_mistakes": [
            {"mistake": "Expecting a `set` to preserve insertion order", "fix": "Use a `dict` or track a `seen` set alongside a result list when order matters."},
        ],
        "quiz": [
            {
                "question": "Which expression safely increments key `k` in dictionary `counts` even if `k` is missing?",
                "options": ["counts[k] += 1", "counts[k] = counts.get(k, 0) + 1", "counts.add(k)", "counts.inc(k)"],
                "correct_index": 1,
                "explanation": "`.get(k, 0)` returns 0 when `k` is not yet in the dictionary.",
            },
        ],
        "practice_prompt": "Given `nums = [2, 4, 2, 7, 4, 9, 2]`, print the count of unique numbers using a `set`.",
        "practice_starter_code": "nums = [2, 4, 2, 7, 4, 9, 2]\n# Print count of unique numbers\n",
        "practice_expected_output": "4",
    },
    {
        "module_number": 14,
        "slug": "stacks-and-queues",
        "title": "Stacks and Queues",
        "summary": "Implement LIFO stacks and FIFO queues with list and collections.deque.",
        "linked_problem_slug": "balanced-parentheses",
        "explanation_markdown": (
            "A **Stack** follows LIFO (Last-In, First-Out): push with `stack.append(x)` and pop from the end with `stack.pop()` in O(1) time.\n\n"
            "A **Queue** follows FIFO (First-In, First-Out): use `collections.deque` with `q.append(x)` and `q.popleft()` in O(1) time."
        ),
        "examples": [
            {
                "title": "Using a stack and deque",
                "code": "from collections import deque\nstack = []\nstack.append(1)\nstack.append(2)\nq = deque(['a', 'b'])\nprint(stack.pop(), q.popleft())",
                "output": "2 a",
                "note": "Avoid list.pop(0) for queues because shifting elements takes O(N) time.",
            }
        ],
        "breakdown": [
            {"step": "1. Bracket matching", "detail": "Push opening brackets onto a stack; on closing brackets check that the stack is non-empty and matches."},
            {"step": "2. Always check emptiness", "detail": "Check `if stack:` before calling `stack.pop()`."},
        ],
        "common_mistakes": [
            {"mistake": "Popping from an empty stack", "fix": "Always check `if not stack:` before `.pop()` to avoid IndexError."},
        ],
        "quiz": [
            {
                "question": "Which Python data structure gives O(1) `popleft()` for implementing a queue?",
                "options": ["list", "tuple", "collections.deque", "set"],
                "correct_index": 2,
                "explanation": "`collections.deque` is a doubly-linked block queue supporting O(1) append and popleft.",
            },
        ],
        "practice_prompt": "Push `10, 20, 30` onto a stack, pop once, and print the remaining top element.",
        "practice_starter_code": "stack = []\n# Push 10, 20, 30, pop once, print top element\n",
        "practice_expected_output": "20",
    },
    {
        "module_number": 15,
        "slug": "data-structures-and-algorithms",
        "title": "Data Structures and Algorithms",
        "summary": "Combine time-complexity analysis, Kadane's algorithm, two pointers, and problem decomposition.",
        "linked_problem_slug": "maximum-subarray-sum",
        "explanation_markdown": (
            "Great problem solving relies on choosing the right algorithm for the constraints.\n\n"
            "- For `N <= 10^5`, an `O(N^2)` nested loop (~10^10 operations) will Time Limit Exceed (TLE), whereas `O(N)` or `O(N log N)` finishes in milliseconds.\n"
            "- **Kadane's Algorithm** finds the maximum contiguous subarray sum in a single `O(N)` pass by tracking `best_ending_here = max(x, best_ending_here + x)`."
        ),
        "examples": [
            {
                "title": "Kadane's algorithm in 6 lines",
                "code": "nums = [-2, 1, -3, 4, -1, 2, 1, -5, 4]\ncur = best = nums[0]\nfor x in nums[1:]:\n    cur = max(x, cur + x)\n    best = max(best, cur)\nprint(best)",
                "output": "6",
                "note": "Subarray [4, -1, 2, 1] sums to 6.",
            }
        ],
        "breakdown": [
            {"step": "1. Read constraints first", "detail": "Constraints tell you the required Big-O complexity before you write a single line."},
            {"step": "2. Brute force -> optimize", "detail": "Start by understanding the brute force, then remove redundant work with hashing, sorting, or DP."},
        ],
        "common_mistakes": [
            {"mistake": "Initializing `best = 0` when all numbers may be negative", "fix": "Initialize `cur = best = nums[0]` so all-negative arrays return the least-negative element."},
        ],
        "quiz": [
            {
                "question": "What is the time complexity of Kadane's Maximum Subarray Sum algorithm?",
                "options": ["O(1)", "O(log N)", "O(N)", "O(N^2)"],
                "correct_index": 2,
                "explanation": "Kadane's algorithm scans the array once in linear O(N) time and O(1) space.",
            },
        ],
        "practice_prompt": "Apply Kadane's algorithm to `[-4, 3, -1, 5, -2]` and print the maximum contiguous subarray sum.",
        "practice_starter_code": "nums = [-4, 3, -1, 5, -2]\n# Compute and print max subarray sum\n",
        "practice_expected_output": "7",
    },
]


def seed_lessons() -> int:
    py_lang = Language.query.filter_by(slug="python").first()
    if not py_lang:
        return 0

    count = 0
    for item in LESSONS_DATA:
        linked_prob = None
        if item.get("linked_problem_slug"):
            linked_prob = Problem.query.filter_by(slug=item["linked_problem_slug"]).first()

        lesson = Lesson.query.filter_by(slug=item["slug"]).first()
        if not lesson:
            lesson = Lesson(
                language_id=py_lang.id,
                module_number=item["module_number"],
                slug=item["slug"],
                title=item["title"],
                summary=item["summary"],
                explanation_markdown=item["explanation_markdown"],
                examples_json=item["examples"],
                breakdown_json=item["breakdown"],
                common_mistakes_json=item["common_mistakes"],
                quiz_json=item["quiz"],
                practice_prompt=item["practice_prompt"],
                practice_starter_code=item["practice_starter_code"],
                practice_expected_output=item["practice_expected_output"],
                linked_problem_id=linked_prob.id if linked_prob else None,
                xp_reward=5,
                is_published=True,
            )
            db.session.add(lesson)
            count += 1
        elif linked_prob and not lesson.linked_problem_id:
            lesson.linked_problem_id = linked_prob.id
    db.session.commit()
    return Lesson.query.count()
