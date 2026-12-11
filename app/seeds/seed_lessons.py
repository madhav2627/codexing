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


JAVA_LESSONS_DATA = [
    {
        "module_number": 1,
        "slug": "introduction-to-java",
        "title": "Introduction to Java",
        "summary": "Write your first Java programs with public class Main, System.out.println(), Scanner input, and clean braces.",
        "linked_problem_slug": "even-or-odd",
        "explanation_markdown": (
            "Java is a strongly typed, object-oriented programming language widely used in backend engineering, Android apps, and competitive programming.\n\n"
            "Every standalone Java program starts execution inside `public static void main(String[] args)` defined inside a `public class` matching the filename (`Main.java`).\n\n"
            "Unlike Python's indentation blocks, Java uses curly braces `{ ... }` for scope and terminates each statement with a semicolon `;`."
        ),
        "examples": [
            {
                "title": "Printing and formatting output",
                "code": (
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        String name = \"Codexing\";\n"
                    "        System.out.println(\"Welcome to \" + name);\n"
                    "    }\n"
                    "}"
                ),
                "output": "Welcome to Codexing",
                "note": "System.out.println() prints text followed by a newline; + concatenates strings cleanly.",
            },
            {
                "title": "Reading integer input cleanly",
                "code": (
                    "import java.util.Scanner;\n\n"
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        int x = Integer.parseInt(\"42\");\n"
                    "        System.out.println(x * 2);\n"
                    "    }\n"
                    "}"
                ),
                "output": "84",
                "note": "Use Scanner(System.in) with sc.nextInt() or Integer.parseInt() when reading input in contests.",
            },
        ],
        "breakdown": [
            {"step": "1. Entry point class Main", "detail": "Judge compilers save your code as Main.java, so keep your outer class named `public class Main`."},
            {"step": "2. Braces and semicolons", "detail": "Wrap class and method bodies in `{ }` and end every executable statement with `;`."},
            {"step": "3. Comments with // or /* */", "detail": "Use `//` for single-line comments to keep code readable."},
        ],
        "common_mistakes": [
            {"mistake": "Naming the public class anything other than Main", "fix": "Always keep `public class Main` so the file compiles cleanly as Main.java."},
            {"mistake": "Forgetting semicolons or mismatched braces", "fix": "Match every `{` with `}` and end statements with `;`."},
        ],
        "quiz": [
            {
                "question": "Which method signature serves as the entry point of a standard Java application?",
                "options": [
                    "def main():",
                    "public static void main(String[] args)",
                    "void start(String args)",
                    "public int Main()",
                ],
                "correct_index": 1,
                "explanation": "The JVM always starts execution at `public static void main(String[] args)`.",
            },
            {
                "question": "How does Java delimit code blocks such as classes, loops, and methods?",
                "options": ["Indentation only", "Square brackets []", "Curly braces {}", "Parentheses ()"],
                "correct_index": 2,
                "explanation": "Java groups statements into blocks using `{` and `}`.",
            },
        ],
        "practice_prompt": "Print the exact text `Hello, Codexing!` on line 1 followed by the sum `15 + 27` on line 2.",
        "practice_starter_code": (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        // Print 'Hello, Codexing!' on line 1 and 15 + 27 on line 2\n"
            "        System.out.println(\"Hello, Codexing!\");\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "Hello, Codexing!\n42",
    },
    {
        "module_number": 2,
        "slug": "java-variables-and-data-types",
        "title": "Variables and Data Types",
        "summary": "Master static typing in Java with int, long, double, char, boolean, String, and explicit type casting.",
        "linked_problem_slug": "temperature-converter",
        "explanation_markdown": (
            "Java is statically typed—you must declare each variable's data type before using it.\n\n"
            "Core primitive and reference types:\n"
            "- `int`: 32-bit signed integers (up to ~2.14 * 10^9)\n"
            "- `long`: 64-bit signed integers (append `L`, e.g., `10000000000L`)\n"
            "- `double`: 64-bit floating-point decimals (`3.14`, `-0.5`)\n"
            "- `char` / `boolean`: Single UTF-16 character (`'A'`) and truth value (`true` / `false`)\n"
            "- `String`: Immutable sequence of characters (`\"hello\"`)"
        ),
        "examples": [
            {
                "title": "Primitives and explicit casting",
                "code": (
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        int count = 5;\n"
                    "        double price = 19.5;\n"
                    "        double total = count * price;\n"
                    "        System.out.println((int) total + \" \" + total);\n"
                    "    }\n"
                    "}"
                ),
                "output": "97 97.5",
                "note": "Multiplying int by double widens to double; `(int)` truncates toward zero.",
            }
        ],
        "breakdown": [
            {"step": "1. Declare type before name", "detail": "Write `int score = 95;` using camelCase naming conventions."},
            {"step": "2. Watch integer overflow", "detail": "Use `long` when multiplying large constraints (e.g., 10^5 * 10^5 exceeds `int`)."},
        ],
        "common_mistakes": [
            {"mistake": "Dividing two `int` values and expecting a decimal", "fix": "Cast at least one operand to `(double)`, e.g. `(double) a / b`."},
            {"mistake": "Using double quotes for a `char` or single quotes for `String`", "fix": "`char` uses single quotes `'A'`; `String` uses double quotes `\"Hello\"`."},
        ],
        "quiz": [
            {
                "question": "What does `(double) (7 / 2)` evaluate to in Java?",
                "options": ["3.5", "3.0", "3", "Compile error"],
                "correct_index": 1,
                "explanation": "`7 / 2` performs integer division first (`3`), then casts `3` to `3.0`. Use `(double) 7 / 2` for `3.5`.",
            },
        ],
        "practice_prompt": "Create `int a = 12` and `int b = 5`, then print integer division `a / b` and floating-point division `(double) a / b` separated by a space.",
        "practice_starter_code": (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        int a = 12;\n"
            "        int b = 5;\n"
            "        // Print integer division and floating-point division separated by a space\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "2 2.4",
    },
    {
        "module_number": 3,
        "slug": "java-operators",
        "title": "Operators",
        "summary": "Apply Java arithmetic, relational, logical, unary increment/decrement, and modulo operators accurately.",
        "linked_problem_slug": "even-or-odd",
        "explanation_markdown": (
            "Operators manipulate numbers, booleans, and bit patterns cleanly in Java.\n\n"
            "Key operators in Java coding challenges:\n"
            "- Arithmetic: `+`, `-`, `*`, `/` (integer quotient for `int`), `%` (modulo remainder)\n"
            "- Increment / Compound: `++`, `--`, `+=`, `-=`, `*=`\n"
            "- Comparison: `==`, `!=`, `<`, `<=`, `>`, `>=` (on primitives)\n"
            "- Logical: `&&` (AND), `||` (OR), `!` (NOT) with short-circuit evaluation\n"
            "- Math helpers: `Math.pow(a, b)`, `Math.abs(x)`, `Math.max(a, b)`"
        ),
        "examples": [
            {
                "title": "Modulo digit extraction and Math.pow",
                "code": (
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        int n = 29;\n"
                    "        System.out.println(\"Last digit: \" + (n % 10));\n"
                    "        System.out.println(\"2^10: \" + (int) Math.pow(2, 10));\n"
                    "    }\n"
                    "}"
                ),
                "output": "Last digit: 9\n2^10: 1024",
                "note": "Java has no `**` power operator; `^` is bitwise XOR, so use Math.pow() or repeated multiplication.",
            }
        ],
        "breakdown": [
            {"step": "1. Integer vs floating division", "detail": "`int / int` drops the fractional remainder; `%` gives the remainder."},
            {"step": "2. Short-circuit logic", "detail": "In `a != 0 && 10 / a > 2`, Java skips evaluating the right side when `a == 0`."},
        ],
        "common_mistakes": [
            {"mistake": "Writing `2 ^ 10` expecting exponentiation", "fix": "In Java `^` is bitwise XOR. Use `(int) Math.pow(2, 10)` or a loop."},
            {"mistake": "Comparing `String` values with `==`", "fix": "Use `s1.equals(s2)` for String content comparison; `==` checks object references."},
        ],
        "quiz": [
            {
                "question": "What does `17 % 5` evaluate to in Java?",
                "options": ["3", "2", "3.4", "12"],
                "correct_index": 1,
                "explanation": "17 divided by 5 is 3 with remainder 2.",
            },
        ],
        "practice_prompt": "Compute the last digit of `num = 4839` and `3^4` (`(int) Math.pow(3, 4)`), printing them on one line separated by a space.",
        "practice_starter_code": (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        int num = 4839;\n"
            "        // Print last digit and 3^4 separated by a space\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "9 81",
    },
    {
        "module_number": 4,
        "slug": "java-conditional-statements",
        "title": "Conditional Statements",
        "summary": "Write decision branches with if, else if, else, boolean expressions, and switch statements.",
        "linked_problem_slug": "leap-year-checker",
        "explanation_markdown": (
            "Conditionals control which code branch executes based on boolean expressions (`true` or `false`).\n\n"
            "Unlike Python, Java requires parentheses around the condition (`if (x >= 10 && x <= 20)`) and does not support chained inequalities like `10 <= x <= 20`."
        ),
        "examples": [
            {
                "title": "Grading tiers with if / else if / else",
                "code": (
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        int score = 84;\n"
                    "        if (score >= 90) {\n"
                    "            System.out.println(\"A\");\n"
                    "        } else if (score >= 80) {\n"
                    "            System.out.println(\"B\");\n"
                    "        } else {\n"
                    "            System.out.println(\"C\");\n"
                    "        }\n"
                    "    }\n"
                    "}"
                ),
                "output": "B",
                "note": "Only the first branch whose condition evaluates to true executes.",
            }
        ],
        "breakdown": [
            {"step": "1. Combine bounds with &&", "detail": "Write range checks explicitly as `low <= x && x < high`."},
            {"step": "2. Prefer switch for fixed values", "detail": "Use `switch` when branching cleanly across discrete integer, char, or String constants."},
        ],
        "common_mistakes": [
            {"mistake": "Writing `if (20 <= temp < 30)`", "fix": "Java rejects chained comparisons; write `if (temp >= 20 && temp < 30)`."},
            {"mistake": "Putting a semicolon after `if (...) ;`", "fix": "A trailing `;` ends the `if` statement prematurely so the block always runs."},
        ],
        "quiz": [
            {
                "question": "Which Java expression correctly checks if `x` is between 1 and 10 inclusive?",
                "options": ["1 <= x <= 10", "x >= 1 && x <= 10", "x >= 1 || x <= 10", "1 < x < 10"],
                "correct_index": 1,
                "explanation": "Java requires combining both comparisons using the logical AND operator `&&`.",
            },
        ],
        "practice_prompt": "Given `int temp = 28`, print `Hot` if `temp >= 30`, `Warm` if `20 <= temp && temp < 30`, else `Cool`.",
        "practice_starter_code": (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        int temp = 28;\n"
            "        // Write your if / else if / else logic\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "Warm",
    },
    {
        "module_number": 5,
        "slug": "java-loops",
        "title": "Loops",
        "summary": "Repeat work cleanly using Java for loops, enhanced for-each loops, while, do-while, break, and continue.",
        "linked_problem_slug": "fizzbuzz-sequence",
        "explanation_markdown": (
            "Java provides three core looping constructs:\n\n"
            "- `for (int i = start; i <= end; i += step)` when iteration bounds are known.\n"
            "- `while (condition)` while a condition remains true.\n"
            "- `do { ... } while (condition);` when the body must execute at least once."
        ),
        "examples": [
            {
                "title": "Summing numbers 1 to 5",
                "code": (
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        int total = 0;\n"
                    "        for (int i = 1; i <= 5; i++) {\n"
                    "            total += i;\n"
                    "        }\n"
                    "        System.out.println(total);\n"
                    "    }\n"
                    "}"
                ),
                "output": "15",
                "note": "Using `i <= 5` includes 5; using `i < 5` stops at 4.",
            }
        ],
        "breakdown": [
            {"step": "1. Initialization, check, update", "detail": "Every `for` header controls starting state, stop condition, and step increment."},
            {"step": "2. Early exits with break/continue", "detail": "`break` exits the innermost loop; `continue` jumps straight to the next iteration."},
        ],
        "common_mistakes": [
            {"mistake": "Off-by-one boundary `< n` vs `<= n`", "fix": "Verify whether the upper endpoint is inclusive before choosing `<` or `<=`."},
            {"mistake": "Forgetting to update the loop variable inside `while`", "fix": "Always advance the counter or state so the `while` condition eventually becomes false."},
        ],
        "quiz": [
            {
                "question": "How many times does `for (int i = 2; i < 9; i += 3)` run?",
                "options": ["2", "3", "4", "Infinite"],
                "correct_index": 1,
                "explanation": "It runs for `i = 2`, `i = 5`, and `i = 8` — 3 iterations total.",
            },
        ],
        "practice_prompt": "Use a `for` loop to print the sum of all even numbers from 1 to 10 inclusive.",
        "practice_starter_code": (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        int total = 0;\n"
            "        // Sum even numbers from 1 to 10 inclusive\n"
            "        System.out.println(total);\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "30",
    },
    {
        "module_number": 6,
        "slug": "java-number-programs",
        "title": "Number Programs",
        "summary": "Implement digit extraction, prime testing up to sqrt(n), palindrome numbers, and Armstrong checks in Java.",
        "linked_problem_slug": "prime-number",
        "explanation_markdown": (
            "Digit-based algorithms in Java use `% 10` to inspect the rightmost digit and `n /= 10` to drop it.\n\n"
            "For primality checks on `n > 1`, testing divisors with `for (long d = 2; d * d <= n; d++)` runs in O(sqrt(N)) time without floating-point rounding bugs."
        ),
        "examples": [
            {
                "title": "Reversing integer digits mathematically",
                "code": (
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        int n = 1234;\n"
                    "        int rev = 0;\n"
                    "        while (n > 0) {\n"
                    "            rev = rev * 10 + (n % 10);\n"
                    "            n /= 10;\n"
                    "        }\n"
                    "        System.out.println(rev);\n"
                    "    }\n"
                    "}"
                ),
                "output": "4321",
                "note": "Keep `long rev` for large 9–10 digit numbers to prevent intermediate overflow.",
            }
        ],
        "breakdown": [
            {"step": "1. Save original value", "detail": "Store `int orig = n;` before mutating `n` when checking palindromes."},
            {"step": "2. Handle n <= 1 cleanly", "detail": "Numbers `<= 1` are never prime; check that first."},
        ],
        "common_mistakes": [
            {"mistake": "Multiplying `d * d` in `int` when `n` approaches `Integer.MAX_VALUE`", "fix": "Use `long d` inside `d * d <= n` so squaring never overflows."},
        ],
        "quiz": [
            {
                "question": "To test if `n = 97` is prime, up to which integer divisor do you need to check?",
                "options": ["96", "48", "9", "97"],
                "correct_index": 2,
                "explanation": "Checking divisors with `d * d <= 97` stops at `d = 9`, which runs in O(sqrt(N)) time.",
            },
        ],
        "practice_prompt": "Calculate and print the sum of digits of `5829` using a `while` loop.",
        "practice_starter_code": (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        int n = 5829;\n"
            "        int sum = 0;\n"
            "        // Compute sum of digits\n"
            "        System.out.println(sum);\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "24",
    },
    {
        "module_number": 7,
        "slug": "java-pattern-programming",
        "title": "Pattern Programming",
        "summary": "Build nested loops and StringBuilder patterns for grids, triangles, numbers, and centered pyramids.",
        "linked_problem_slug": "pyramid-pattern",
        "explanation_markdown": (
            "Pattern problems sharpen nested-loop thinking: the outer loop iterates over rows (`i = 1..n`), and inner loops print spaces and symbols.\n\n"
            "In Java, you can use nested `for` loops with `System.out.print()` / `System.out.println()` or Java 11+'s `\"*\".repeat(k)`."
        ),
        "examples": [
            {
                "title": "Right triangle of stars (n = 3)",
                "code": (
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        for (int i = 1; i <= 3; i++) {\n"
                    "            for (int j = 0; j < i; j++) {\n"
                    "                System.out.print(\"*\");\n"
                    "            }\n"
                    "            System.out.println();\n"
                    "        }\n"
                    "    }\n"
                    "}"
                ),
                "output": "*\n**\n***",
                "note": "Row i prints i stars and ends with println().",
            }
        ],
        "breakdown": [
            {"step": "1. Compute row formulas", "detail": "Determine exact space and character counts in row `i` before coding nested loops."},
            {"step": "2. Print cleanly", "detail": "Avoid stray trailing spaces after the last symbol on a line."},
        ],
        "common_mistakes": [
            {"mistake": "Calling `System.out.println()` inside the inner loop", "fix": "Use `System.out.print()` inside the inner loop and `System.out.println()` once per row."},
        ],
        "quiz": [
            {
                "question": "In a centered pyramid of height `n = 4`, how many stars appear on row `i` (1-indexed)?",
                "options": ["i", "2 * i", "2 * i - 1", "n - i"],
                "correct_index": 2,
                "explanation": "Rows 1..4 contain 1, 3, 5, and 7 stars respectively (`2 * i - 1`).",
            },
        ],
        "practice_prompt": "Print a 3-row right triangle using `#`: row 1 has `#`, row 2 has `##`, row 3 has `###`.",
        "practice_starter_code": (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        for (int i = 1; i <= 3; i++) {\n"
            "            // Print i '#' characters, then newline\n"
            "        }\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "#\n##\n###",
    },
    {
        "module_number": 8,
        "slug": "java-arrays-and-lists",
        "title": "Arrays and ArrayList",
        "summary": "Work with fixed-size Java arrays (int[]), Arrays helpers, dynamic ArrayList<Integer>, and single-pass scans.",
        "linked_problem_slug": "find-second-largest-element",
        "explanation_markdown": (
            "Java arrays (`int[] arr = new int[n];`) have fixed size and O(1) indexed lookup via `arr[i]` and `.length`.\n\n"
            "When size grows dynamically, use `ArrayList<Integer>` with `.add(x)`, `.get(i)`, `.set(i, v)`, and `.size()`."
        ),
        "examples": [
            {
                "title": "Traversing and printing an array",
                "code": (
                    "import java.util.Arrays;\n\n"
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        int[] arr = {10, 20, 30, 40};\n"
                    "        int[] sub = Arrays.copyOfRange(arr, 1, 3);\n"
                    "        System.out.println(Arrays.toString(sub) + \" len=\" + arr.length);\n"
                    "    }\n"
                    "}"
                ),
                "output": "[20, 30] len=4",
                "note": "Printing an array directly prints its memory hash; use Arrays.toString(arr) to format elements.",
            }
        ],
        "breakdown": [
            {"step": "1. Length property vs method", "detail": "Arrays use `arr.length` (field); `ArrayList` uses `list.size()` (method)."},
            {"step": "2. Clone before mutating", "detail": "Use `arr.clone()` or `Arrays.copyOf()` so copies don't alias the original array."},
        ],
        "common_mistakes": [
            {"mistake": "Accessing index `arr.length`", "fix": "Valid indices run from `0` to `arr.length - 1`; index `arr.length` throws `ArrayIndexOutOfBoundsException`."},
        ],
        "quiz": [
            {
                "question": "What is the time complexity of reading `arr[k]` in a Java `int[]` array?",
                "options": ["O(1)", "O(log N)", "O(N)", "O(N log N)"],
                "correct_index": 0,
                "explanation": "Arrays occupy contiguous memory in Java, providing O(1) random access.",
            },
        ],
        "practice_prompt": "Given `int[] nums = {3, 8, 2, 10, 5}`, print the sum of elements at even indices (`0, 2, 4`).",
        "practice_starter_code": (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        int[] nums = {3, 8, 2, 10, 5};\n"
            "        // Print sum of elements at even indices (0, 2, 4)\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "10",
    },
    {
        "module_number": 9,
        "slug": "java-strings",
        "title": "Strings",
        "summary": "Manipulate immutable Strings, compare with .equals(), use StringBuilder, and count characters cleanly.",
        "linked_problem_slug": "anagram-checker",
        "explanation_markdown": (
            "`String` objects in Java are immutable.\n\n"
            "Important methods: `.length()`, `.charAt(i)`, `.toLowerCase()`, `.trim()`, `.substring(a, b)`, and `.toCharArray()`.\n\n"
            "Always build strings inside loops using `StringBuilder` (`O(N)`) rather than repeated `+=` (`O(N^2)`)."
        ),
        "examples": [
            {
                "title": "Case-insensitive palindrome check with StringBuilder",
                "code": (
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        String s = \"RaceCar\".toLowerCase();\n"
                    "        String rev = new StringBuilder(s).reverse().toString();\n"
                    "        System.out.println(s.equals(rev));\n"
                    "    }\n"
                    "}"
                ),
                "output": "true",
                "note": "Notice `.equals()` compares string contents while `==` only checks reference identity.",
            }
        ],
        "breakdown": [
            {"step": "1. Always compare via .equals()", "detail": "Never compare Java strings with `==` unless checking if two variables point to the exact same object."},
            {"step": "2. StringBuilder in loops", "detail": "Append characters with `sb.append(ch)` and call `sb.toString()` once at the end."},
        ],
        "common_mistakes": [
            {"mistake": "Checking `a == b` on two Strings read from input", "fix": "Use `a.equals(b)` or `a.equalsIgnoreCase(b)`."},
        ],
        "quiz": [
            {
                "question": "Which helper joins array elements `String[] words = {\"code\", \"crew\"}` with `-` in Java 8+?",
                "options": [
                    "words.join(\"-\")",
                    "String.join(\"-\", words)",
                    "join(\"-\", words)",
                    "Arrays.join(words, \"-\")",
                ],
                "correct_index": 1,
                "explanation": "Java's `String.join(delimiter, elements)` joins strings cleanly with the chosen separator.",
            },
        ],
        "practice_prompt": "Count how many vowels (`a, e, i, o, u`, case-insensitive) appear in `\"Codexing Platform\"` and print the count.",
        "practice_starter_code": (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        String text = \"Codexing Platform\";\n"
            "        // Count vowels and print total\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "5",
    },
    {
        "module_number": 10,
        "slug": "java-methods",
        "title": "Methods",
        "summary": "Organize reusable static helper methods in Java with explicit parameter types and return values.",
        "linked_problem_slug": "perfect-number",
        "explanation_markdown": (
            "In Java, functions inside a class are called **methods**. Helper methods called from `main()` are typically declared `static`.\n\n"
            "Every method specifies its return type (`int`, `boolean`, `String`, or `void` when returning nothing) alongside typed parameters."
        ),
        "examples": [
            {
                "title": "Pure static helper method",
                "code": (
                    "public class Main {\n"
                    "    static boolean isEven(int n) {\n"
                    "        return n % 2 == 0;\n"
                    "    }\n\n"
                    "    public static void main(String[] args) {\n"
                    "        System.out.println(isEven(14));\n"
                    "    }\n"
                    "}"
                ),
                "output": "true",
                "note": "Keep computation helpers pure (`return` values instead of printing directly).",
            }
        ],
        "breakdown": [
            {"step": "1. Declare static helpers in Main", "detail": "Since `main` is `static`, helpers called directly from `main` should also be `static`."},
            {"step": "2. Explicit return paths", "detail": "Every non-void method must return a value on every reachable branch, or javac reports an error."},
        ],
        "common_mistakes": [
            {"mistake": "Calling an instance method directly from `main` without `static`", "fix": "Add the `static` keyword to helper methods or instantiate `Main`."},
        ],
        "quiz": [
            {
                "question": "Which return type must a Java method declare when it does not return any value?",
                "options": ["None", "null", "void", "empty"],
                "correct_index": 2,
                "explanation": "Java uses the `void` keyword to indicate a method returns no value.",
            },
        ],
        "practice_prompt": "Define `static int squareSum(int a, int b)` returning `a * a + b * b`, then print `squareSum(3, 4)` in `main`.",
        "practice_starter_code": (
            "public class Main {\n"
            "    static int squareSum(int a, int b) {\n"
            "        // Return a*a + b*b\n"
            "        return 0;\n"
            "    }\n\n"
            "    public static void main(String[] args) {\n"
            "        System.out.println(squareSum(3, 4));\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "25",
    },
    {
        "module_number": 11,
        "slug": "java-recursion",
        "title": "Recursion",
        "summary": "Write recursive Java methods with base cases, stack-frame awareness, and divide-and-conquer logic.",
        "linked_problem_slug": "factorial-using-recursion",
        "explanation_markdown": (
            "Recursion occurs when a Java method calls itself on a smaller subproblem.\n\n"
            "Every valid recursive method requires:\n"
            "1. A **base case** returning immediately without calling itself.\n"
            "2. A **recursive step** shrinking inputs strictly toward the base case."
        ),
        "examples": [
            {
                "title": "Recursive factorial using long",
                "code": (
                    "public class Main {\n"
                    "    static long fact(int n) {\n"
                    "        if (n <= 1) return 1;\n"
                    "        return n * fact(n - 1);\n"
                    "    }\n\n"
                    "    public static void main(String[] args) {\n"
                    "        System.out.println(fact(5));\n"
                    "    }\n"
                    "}"
                ),
                "output": "120",
                "note": "Using `long` accommodates up to 20! safely before overflowing 64-bit integers.",
            }
        ],
        "breakdown": [
            {"step": "1. Write base case first", "detail": "Handle `n <= 1` at the very top of the method."},
            {"step": "2. Watch stack depth", "detail": "Deep recursion (~10,000+ frames) throws `StackOverflowError`; use loops when `N` is large."},
        ],
        "common_mistakes": [
            {"mistake": "Omitting or unreachable base case", "fix": "Verify every recursive call strictly progresses toward the terminating condition."},
        ],
        "quiz": [
            {
                "question": "Which runtime error does the JVM throw if recursion runs indefinitely without reaching a base case?",
                "options": ["RecursionError", "StackOverflowError", "OutOfMemoryException", "InfiniteLoopError"],
                "correct_index": 1,
                "explanation": "Exceeding the JVM call stack throws `java.lang.StackOverflowError`.",
            },
        ],
        "practice_prompt": "Implement recursive `static int sumToN(int n)` returning `1 + 2 + ... + n`, and print `sumToN(6)`.",
        "practice_starter_code": (
            "public class Main {\n"
            "    static int sumToN(int n) {\n"
            "        // Implement recursive sum 1..n\n"
            "        return 0;\n"
            "    }\n\n"
            "    public static void main(String[] args) {\n"
            "        System.out.println(sumToN(6));\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "21",
    },
    {
        "module_number": 12,
        "slug": "java-searching-and-sorting",
        "title": "Searching and Sorting",
        "summary": "Implement overflow-safe O(log N) binary search and sort arrays or lists with Arrays.sort() and Collections.sort().",
        "linked_problem_slug": "binary-search",
        "explanation_markdown": (
            "Linear search inspects elements sequentially in O(N) time, whereas binary search cuts a **sorted** array in half each step in O(log N) time.\n\n"
            "Java's `Arrays.sort(arr)` sorts primitive arrays in ascending order and `mid = lo + (hi - lo) / 2` avoids integer overflow when `lo + hi` exceeds `Integer.MAX_VALUE`."
        ),
        "examples": [
            {
                "title": "Overflow-safe binary search",
                "code": (
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        int[] arr = {2, 5, 8, 12, 16};\n"
                    "        int target = 12, lo = 0, hi = arr.length - 1, ans = -1;\n"
                    "        while (lo <= hi) {\n"
                    "            int mid = lo + (hi - lo) / 2;\n"
                    "            if (arr[mid] == target) { ans = mid; break; }\n"
                    "            else if (arr[mid] < target) lo = mid + 1;\n"
                    "            else hi = mid - 1;\n"
                    "        }\n"
                    "        System.out.println(ans);\n"
                    "    }\n"
                    "}"
                ),
                "output": "3",
                "note": "Returns index 3 in O(log N) comparisons.",
            }
        ],
        "breakdown": [
            {"step": "1. Compute mid safely", "detail": "Prefer `lo + (hi - lo) / 2` over `(lo + hi) / 2` in strongly typed 32-bit `int` arithmetic."},
            {"step": "2. Shrink interval strictly", "detail": "Always update `lo = mid + 1` or `hi = mid - 1` so `while (lo <= hi)` terminates."},
        ],
        "common_mistakes": [
            {"mistake": "Running binary search on an unsorted array", "fix": "Ensure the input is monotonic or call `Arrays.sort(arr)` beforehand if needed."},
        ],
        "quiz": [
            {
                "question": "Why is `lo + (hi - lo) / 2` preferred over `(lo + hi) / 2` in Java binary search?",
                "options": [
                    "It is faster to execute",
                    "It prevents 32-bit int addition overflow",
                    "Arrays.sort requires it",
                    "It works on unsorted arrays",
                ],
                "correct_index": 1,
                "explanation": "If `lo + hi` exceeds `Integer.MAX_VALUE`, `(lo + hi) / 2` overflows negative; subtracting `hi - lo` avoids overflow.",
            },
        ],
        "practice_prompt": "Find and print the index of `19` in `{4, 7, 11, 19, 25, 30}` using binary search.",
        "practice_starter_code": (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        int[] arr = {4, 7, 11, 19, 25, 30};\n"
            "        int target = 19;\n"
            "        // Implement binary search and print the index\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "3",
    },
    {
        "module_number": 13,
        "slug": "java-hashmaps-and-hashsets",
        "title": "HashMaps and HashSets",
        "summary": "Achieve O(1) average lookup in Java using HashMap<K, V> and HashSet<T> from java.util.",
        "linked_problem_slug": "two-sum",
        "explanation_markdown": (
            "`HashMap<K, V>` maps keys to values in O(1) average time—essential for frequency counting and Two Sum.\n\n"
            "`HashSet<T>` stores unique elements and checks `.contains(x)` in O(1) average time."
        ),
        "examples": [
            {
                "title": "Counting character frequencies with getOrDefault",
                "code": (
                    "import java.util.HashMap;\n\n"
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        HashMap<Character, Integer> freq = new HashMap<>();\n"
                    "        for (char ch : \"banana\".toCharArray()) {\n"
                    "            freq.put(ch, freq.getOrDefault(ch, 0) + 1);\n"
                    "        }\n"
                    "        System.out.println(freq.get('a') + \" \" + freq.get('n'));\n"
                    "    }\n"
                    "}"
                ),
                "output": "3 2",
                "note": "`freq.getOrDefault(ch, 0)` avoids NullPointerException when seeing a key for the first time.",
            }
        ],
        "breakdown": [
            {"step": "1. Use wrapper types", "detail": "Generics require `Integer` / `Character` instead of primitives (`int` / `char`)."},
            {"step": "2. Avoid NullPointerException", "detail": "Use `.getOrDefault(key, 0)` before incrementing counts."},
        ],
        "common_mistakes": [
            {"mistake": "Calling `map.get(k) + 1` before `k` exists in the map", "fix": "`map.get(k)` returns `null`; use `map.getOrDefault(k, 0) + 1`."},
        ],
        "quiz": [
            {
                "question": "Which expression safely increments key `k` inside `HashMap<String, Integer> counts`?",
                "options": [
                    "counts[k]++",
                    "counts.put(k, counts.getOrDefault(k, 0) + 1)",
                    "counts.add(k)",
                    "counts.put(k, counts.get(k) + 1)",
                ],
                "correct_index": 1,
                "explanation": "`getOrDefault(k, 0)` safely defaults missing keys to `0` instead of `null`.",
            },
        ],
        "practice_prompt": "Given `int[] nums = {2, 4, 2, 7, 4, 9, 2}`, print the number of unique elements using a `HashSet<Integer>`.",
        "practice_starter_code": (
            "import java.util.HashSet;\n\n"
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        int[] nums = {2, 4, 2, 7, 4, 9, 2};\n"
            "        // Print count of unique numbers using HashSet\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "4",
    },
    {
        "module_number": 14,
        "slug": "java-stacks-and-queues",
        "title": "Stacks and Queues",
        "summary": "Use ArrayDeque<T> in Java for fast O(1) LIFO stacks and FIFO queues without legacy Stack overhead.",
        "linked_problem_slug": "balanced-parentheses",
        "explanation_markdown": (
            "In modern Java, `ArrayDeque<T>` implements both a fast **LIFO Stack** (`push()`, `pop()`, `peek()`) and a **FIFO Queue** (`offer()`, `poll()`, `peek()`) in O(1) amortized time.\n\n"
            "Prefer `ArrayDeque` over legacy `java.util.Stack` or `LinkedList` for single-threaded competitive programming."
        ),
        "examples": [
            {
                "title": "Using ArrayDeque as Stack and Queue",
                "code": (
                    "import java.util.ArrayDeque;\n"
                    "import java.util.Deque;\n"
                    "import java.util.Queue;\n\n"
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        Deque<Integer> stack = new ArrayDeque<>();\n"
                    "        stack.push(1);\n"
                    "        stack.push(2);\n"
                    "        Queue<String> q = new ArrayDeque<>();\n"
                    "        q.offer(\"a\");\n"
                    "        q.offer(\"b\");\n"
                    "        System.out.println(stack.pop() + \" \" + q.poll());\n"
                    "    }\n"
                    "}"
                ),
                "output": "2 a",
                "note": "`stack.pop()` removes the top (`2`), while `q.poll()` removes the front (`a`).",
            }
        ],
        "breakdown": [
            {"step": "1. Bracket validation", "detail": "Push opening brackets onto `Deque<Character>`; verify matching top before calling `pop()`."},
            {"step": "2. Guard empty pops", "detail": "Check `!stack.isEmpty()` before calling `.pop()` or `.peek()`."},
        ],
        "common_mistakes": [
            {"mistake": "Calling `pop()` on an empty Deque", "fix": "Always check `!stack.isEmpty()` first to avoid `NoSuchElementException`."},
        ],
        "quiz": [
            {
                "question": "Which class is recommended in modern Java for O(1) LIFO stacks and FIFO queues?",
                "options": ["ArrayList", "HashSet", "ArrayDeque", "Vector"],
                "correct_index": 2,
                "explanation": "`ArrayDeque` avoids synchronization overhead and cache misses, giving O(1) push/pop and offer/poll.",
            },
        ],
        "practice_prompt": "Push `10`, `20`, `30` onto an `ArrayDeque<Integer>` stack, pop once, and print the remaining top element with `.peek()`.",
        "practice_starter_code": (
            "import java.util.ArrayDeque;\n"
            "import java.util.Deque;\n\n"
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        Deque<Integer> stack = new ArrayDeque<>();\n"
            "        // Push 10, 20, 30, pop once, print top element\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "20",
    },
    {
        "module_number": 15,
        "slug": "java-data-structures-and-algorithms",
        "title": "Data Structures and Algorithms",
        "summary": "Combine Big-O constraint analysis, Kadane's algorithm, Fast I/O thoughts, and optimal data structures in Java.",
        "linked_problem_slug": "maximum-subarray-sum",
        "explanation_markdown": (
            "Competitive Java solutions pair clean algorithmic complexity with the right collection types.\n\n"
            "- For `N <= 10^5`, an `O(N^2)` loop exceeds the 1–2s limit, while an `O(N)` or `O(N log N)` pass finishes quickly in Java.\n"
            "- **Kadane's Algorithm** finds the maximum contiguous subarray sum in a single `O(N)` pass via `cur = Math.max(nums[i], cur + nums[i])`."
        ),
        "examples": [
            {
                "title": "Kadane's algorithm in Java",
                "code": (
                    "public class Main {\n"
                    "    public static void main(String[] args) {\n"
                    "        int[] nums = {-2, 1, -3, 4, -1, 2, 1, -5, 4};\n"
                    "        int cur = nums[0], best = nums[0];\n"
                    "        for (int i = 1; i < nums.length; i++) {\n"
                    "            cur = Math.max(nums[i], cur + nums[i]);\n"
                    "            best = Math.max(best, cur);\n"
                    "        }\n"
                    "        System.out.println(best);\n"
                    "    }\n"
                    "}"
                ),
                "output": "6",
                "note": "Subarray `{4, -1, 2, 1}` gives the optimal sum `6`.",
            }
        ],
        "breakdown": [
            {"step": "1. Check constraints for int vs long", "detail": "Sums of `10^5` integers up to `10^9` require `long` in Java."},
            {"step": "2. Optimize brute force", "detail": "Start from O(N^2) clarity, then apply HashMap, sorting, two pointers, or Kadane's DP."},
        ],
        "common_mistakes": [
            {"mistake": "Initializing `best = 0` when arrays can contain all negative numbers", "fix": "Initialize `cur = nums[0]` and `best = nums[0]`."},
        ],
        "quiz": [
            {
                "question": "What is the time complexity of Kadane's Maximum Subarray Sum algorithm?",
                "options": ["O(1)", "O(log N)", "O(N)", "O(N^2)"],
                "correct_index": 2,
                "explanation": "Kadane's algorithm processes each element once in O(N) time and O(1) extra space.",
            },
        ],
        "practice_prompt": "Apply Kadane's algorithm to `int[] nums = {-4, 3, -1, 5, -2}` and print the maximum contiguous subarray sum.",
        "practice_starter_code": (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        int[] nums = {-4, 3, -1, 5, -2};\n"
            "        // Compute and print max subarray sum\n"
            "    }\n"
            "}\n"
        ),
        "practice_expected_output": "7",
    },
]


def _seed_track_lessons(lang: Language, items: list[dict]) -> None:
    if not lang:
        return
    for item in items:
        linked_prob = None
        if item.get("linked_problem_slug"):
            linked_prob = Problem.query.filter_by(slug=item["linked_problem_slug"]).first()

        lesson = Lesson.query.filter_by(slug=item["slug"]).first()
        if not lesson:
            lesson = Lesson(
                language_id=lang.id,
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
        elif linked_prob and not lesson.linked_problem_id:
            lesson.linked_problem_id = linked_prob.id


def sync_language_curriculum_flags() -> None:
    """Keep Language.has_curriculum aligned with whether published lessons exist."""
    for lang in Language.query.all():
        lang.has_curriculum = Lesson.query.filter_by(language_id=lang.id, is_published=True).count() > 0


def seed_lessons() -> int:
    py_lang = Language.query.filter_by(slug="python").first()
    java_lang = Language.query.filter_by(slug="java").first()

    _seed_track_lessons(py_lang, LESSONS_DATA)
    _seed_track_lessons(java_lang, JAVA_LESSONS_DATA)
    db.session.flush()
    sync_language_curriculum_flags()
    db.session.commit()
    return Lesson.query.count()
