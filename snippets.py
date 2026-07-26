"""
snippets.py — problem bank for the adaptive code-builder game.

Each problem provides:
  target        — the correct lines, in order
  distractors   — ONE plausible wrong line per problem (the most
                   instructive mistake for that concept: an
                   off-by-one, an inverted condition, a swapped
                   operator, etc.) so picking correctly still takes
                   real understanding, while keeping the beginner-
                   sized grid small and the right answer easy to spot.
  explanations  — why the distractor is wrong (shown as feedback)
  correct_notes — why each correct line belongs where it does (shown on
                   hints / after a correct pick)

Having several problems (not just one) lets the adaptive hint system
generalise across different learners and different code, rather than
overfitting its hint policy to a single exercise.
"""

PROBLEMS = [
    {
        "name": "Even or Odd",
        "description": "Check whether a number is even or odd",
        "target": [
            "n = 12",
            "if n % 2 == 0:",
            "  print(\"Even\")",
            "else:",
            "  print(\"Odd\")",
        ],
        "distractors": [
            "if n % 2 == 1:",
        ],
        "explanations": {
            "if n % 2 == 1:": "Checks for a remainder of 1, which tests for odd — the wrong condition for this branch.",
        },
        "correct_notes": {
            0: "Store the number to check in a variable.",
            1: "Use % to test whether dividing by 2 leaves no remainder.",
            2: "If the remainder is 0, the number is even.",
            3: "else covers every other case.",
            4: "Any number that isn't even must be odd.",
        },
    },
    {
        "name": "Positive, Negative, or Zero",
        "description": "Classify a number as positive, negative, or zero",
        "target": [
            "n = -5",
            "if n > 0:",
            "  print(\"Positive\")",
            "elif n < 0:",
            "  print(\"Negative\")",
            "else:",
            "  print(\"Zero\")",
        ],
        "distractors": [
            "else if n < 0:",
        ],
        "explanations": {
            "else if n < 0:": "Python doesn't use 'else if' — the correct keyword is 'elif'.",
        },
        "correct_notes": {
            0: "Store the number to classify.",
            1: "First check if it's greater than 0.",
            2: "If true, it's positive.",
            3: "Otherwise, check if it's less than 0.",
            4: "If true, it's negative.",
            5: "else catches whatever's left over...",
            6: "...meaning n must be exactly 0.",
        },
    },
    {
        "name": "Print 1 to 10",
        "description": "Print the numbers from 1 to 10 using a loop",
        "target": [
            "for i in range(1, 11):",
            "  print(i)",
        ],
        "distractors": [
            "for i in range(1, 10):",
        ],
        "explanations": {
            "for i in range(1, 10):": "range(1, 10) stops before 10, so it only prints 1 through 9.",
        },
        "correct_notes": {
            0: "range(1, 11) produces 1 through 10 (the stop value is exclusive).",
            1: "Print each value of i as the loop runs.",
        },
    },
    {
        "name": "Sum 1 to 10",
        "description": "Add up the numbers from 1 to 10 using a loop",
        "target": [
            "total = 0",
            "for i in range(1, 11):",
            "  total = total + i",
            "print(total)",
        ],
        "distractors": [
            "  total = i",
        ],
        "explanations": {
            "  total = i": "Overwrites total with i each time instead of adding to it — only the last value survives.",
        },
        "correct_notes": {
            0: "Start with a running total of 0.",
            1: "Loop through every number from 1 to 10.",
            2: "Add the current number to the running total each time.",
            3: "Print the final total after the loop finishes.",
        },
    },
    {
        "name": "Largest of Two",
        "description": "Find the larger of two numbers",
        "target": [
            "a = 8",
            "b = 15",
            "if a > b:",
            "  print(a)",
            "else:",
            "  print(b)",
        ],
        "distractors": [
            "if a < b:",
        ],
        "explanations": {
            "if a < b:": "This is the opposite comparison — it would treat the smaller number as the one to print.",
        },
        "correct_notes": {
            0: "Store the first number.",
            1: "Store the second number.",
            2: "Compare the two numbers.",
            3: "If a is bigger, print a.",
            4: "Otherwise (a is not bigger than b)...",
            5: "...print b, since it must be the larger one.",
        },
    },
    {
        "name": "Multiplication Table",
        "description": "Print the multiplication table of a number",
        "target": [
            "n = 5",
            "for i in range(1, 11):",
            "  print(n * i)",
        ],
        "distractors": [
            "  print(n + i)",
        ],
        "explanations": {
            "  print(n + i)": "Adds instead of multiplying — this isn't a multiplication table.",
        },
        "correct_notes": {
            0: "Pick the number to build a table for.",
            1: "Loop i from 1 to 10 (inclusive).",
            2: "Print n multiplied by the current i.",
        },
    },
    {
        "name": "Countdown 10 to 1",
        "description": "Count down from 10 to 1 using a while loop",
        "target": [
            "n = 10",
            "while n >= 1:",
            "  print(n)",
            "  n = n - 1",
        ],
        "distractors": [
            "while n > 1:",
        ],
        "explanations": {
            "while n > 1:": "Stops as soon as n reaches 1, so 1 itself never gets printed.",
        },
        "correct_notes": {
            0: "Start the countdown at 10.",
            1: "Keep looping as long as n hasn't gone below 1.",
            2: "Print the current value.",
            3: "Decrease n by 1 each time so the loop eventually ends.",
        },
    },
    {
        "name": "FizzBuzz",
        "description": "Print Fizz, Buzz, FizzBuzz, or the number for 1 to 15",
        "target": [
            "for i in range(1, 16):",
            "  if i % 3 == 0 and i % 5 == 0:",
            "    print(\"FizzBuzz\")",
            "  elif i % 3 == 0:",
            "    print(\"Fizz\")",
            "  elif i % 5 == 0:",
            "    print(\"Buzz\")",
            "  else:",
            "    print(i)",
        ],
        "distractors": [
            "  if i % 3 == 0 or i % 5 == 0:",
        ],
        "explanations": {
            "  if i % 3 == 0 or i % 5 == 0:": "Using 'or' here matches numbers divisible by only one of 3 or 5 too early — the combined FizzBuzz case needs 'and'.",
        },
        "correct_notes": {
            0: "Loop through every number from 1 to 15.",
            1: "First check the special case — divisible by both 3 and 5.",
            2: "Print FizzBuzz for that case.",
            3: "Otherwise, check divisible by 3 alone.",
            4: "Print Fizz for that case.",
            5: "Otherwise, check divisible by 5 alone.",
            6: "Print Buzz for that case.",
            7: "If none of the above matched...",
            8: "...just print the number itself.",
        },
    },
    {
        "name": "Sum of Digits",
        "description": "Add up the digits of a number using a while loop",
        "target": [
            "n = 253",
            "total = 0",
            "while n > 0:",
            "  digit = n % 10",
            "  total = total + digit",
            "  n = n // 10",
            "print(total)",
        ],
        "distractors": [
            "  n = n / 10",
        ],
        "explanations": {
            "  n = n / 10": "Regular division keeps a decimal, so n never reaches exactly 0 — this loop would run forever.",
        },
        "correct_notes": {
            0: "Start with the number whose digits we want to sum.",
            1: "Start a running total at 0.",
            2: "Keep looping as long as there are digits left.",
            3: "Get the last digit using % 10.",
            4: "Add that digit to the running total.",
            5: "Remove the last digit using integer division // 10.",
            6: "Print the final sum once all digits are processed.",
        },
    },
    {
        "name": "Factorial (Loop)",
        "description": "Compute a factorial using a loop instead of recursion",
        "target": [
            "n = 5",
            "fact = 1",
            "for i in range(1, n + 1):",
            "  fact = fact * i",
            "print(fact)",
        ],
        "distractors": [
            "for i in range(1, n):",
        ],
        "explanations": {
            "for i in range(1, n):": "Stops one short of n, so the loop never multiplies by n itself.",
        },
        "correct_notes": {
            0: "Pick the number to compute the factorial of.",
            1: "Start the running product at 1 (the multiplicative identity).",
            2: "Loop i from 1 to n (inclusive).",
            3: "Multiply the running product by the current i.",
            4: "Print the final factorial once the loop finishes.",
        },
    },
    {
        "name": "Frog Jump",
        "description": "Find the frog's position after k jumps of size a",
        "target": [
            "a = int(input())",
            "k = int(input())",
            "pos = a * k",
            "print(pos)",
        ],
        "distractors": [
            "pos = a + k",
        ],
        "explanations": {
            "pos = a + k": "Adds the two numbers instead of multiplying — the frog jumps a units, k times, which is repeated addition (multiplication), not a single sum.",
        },
        "correct_notes": {
            0: "Read the jump size a as an integer.",
            1: "Read the number of jumps k as an integer.",
            2: "Total distance is jump size times number of jumps.",
            3: "Print the frog's final position.",
        },
    },
    {
        "name": "Monthly Salary",
        "description": "Read employee number, hours worked, and hourly pay; print the total salary",
        "target": [
            "emp_id = input()",
            "hours = float(input())",
            "rate = float(input())",
            "salary = hours * rate",
            "print(emp_id, salary)",
        ],
        "distractors": [
            "salary = hours + rate",
        ],
        "explanations": {
            "salary = hours + rate": "Adds the two values instead of multiplying — salary should scale with both hours and rate, not their sum.",
        },
        "correct_notes": {
            0: "Read the employee's number/ID (kept as-is, just to identify them).",
            1: "Read hours worked as a float, since hours can be fractional.",
            2: "Read the hourly pay rate as a float.",
            3: "Multiply hours by the hourly rate to get the total salary.",
            4: "Print both the employee number and the computed salary.",
        },
    },
    {
        "name": "Digits MSB to LSB",
        "description": "Print the digits of a 3-digit integer left-to-right, no loops/functions/conditionals",
        "target": [
            "x = int(input())",
            "print(x // 100)",
            "print((x // 10) % 10)",
            "print(x % 10)",
        ],
        "distractors": [
            "print(x % 100)",
        ],
        "explanations": {
            "print(x % 100)": "This gives the last TWO digits combined (e.g. 56 from 256), not just the single ones digit.",
        },
        "correct_notes": {
            0: "Read the integer input.",
            1: "Dividing by 100 isolates the hundreds digit (the MSB) for a 3-digit number.",
            2: "Divide by 10 to drop the last digit, then %10 pulls out the tens digit.",
            3: "The remainder after dividing by 10 is the ones digit (the LSB).",
        },
    },
    {
        "name": "All Digits Even",
        "description": "Check whether every digit of a 4-digit number is even — no loops, no conditionals",
        "target": [
            "n = int(input())",
            "e1 = (n // 1000) % 2 == 0",
            "e2 = (n // 100 % 10) % 2 == 0",
            "e3 = (n // 10 % 10) % 2 == 0",
            "e4 = (n % 10) % 2 == 0",
            "print(e1 and e2 and e3 and e4)",
        ],
        "distractors": [
            "print(e1 or e2 or e3 or e4)",
        ],
        "explanations": {
            "print(e1 or e2 or e3 or e4)": "Using 'or' is True if even just ONE digit is even — Bean only wins if ALL four digits are even, which needs 'and'.",
        },
        "correct_notes": {
            0: "Read the 4-digit integer input.",
            1: "The thousands digit is n // 1000 for a 4-digit number; check if it's even.",
            2: "Extract the hundreds digit (divide by 100, then %10) and check evenness.",
            3: "Extract the tens digit (divide by 10, then %10) and check evenness.",
            4: "The ones digit is n % 10; check if it's even.",
            5: "All four digits are even only if every single check is True — combine them with 'and'.",
        },
    },
    {
        "name": "Even Numbers 1-20",
        "description": "Print every even number from 1 to 20 using a for loop",
        "target": [
            "for i in range(2, 21, 2):",
            "  print(i)",
        ],
        "distractors": [
            "for i in range(1, 21, 2):",
        ],
        "explanations": {
            "for i in range(1, 21, 2):": "Starting at 1 and stepping by 2 walks through the ODD numbers, not the even ones.",
        },
        "correct_notes": {
            0: "Start at 2, stop just past 20, and step by 2 to land on every even number.",
            1: "Print each value of i as the loop runs.",
        },
    },
    {
        "name": "Sum of Squares 1-5",
        "description": "Add up the squares of the numbers from 1 to 5 using a loop",
        "target": [
            "total = 0",
            "for i in range(1, 6):",
            "  total = total + i * i",
            "print(total)",
        ],
        "distractors": [
            "  total = total + i",
        ],
        "explanations": {
            "  total = total + i": "Adds i itself instead of i squared — this computes a plain sum, not a sum of squares.",
        },
        "correct_notes": {
            0: "Start with a running total of 0.",
            1: "Loop through every number from 1 to 5.",
            2: "Square the current number and add it to the running total.",
            3: "Print the final total once the loop finishes.",
        },
    },
    {
        "name": "Count Vowels",
        "description": "Count how many vowels appear in a word using a loop",
        "target": [
            "word = \"banana\"",
            "vowels = \"aeiou\"",
            "count = 0",
            "for ch in word:",
            "  if ch in vowels:",
            "    count = count + 1",
            "print(count)",
        ],
        "distractors": [
            "  count = count + 1",
        ],
        "explanations": {
            "  count = count + 1": "This is dedented one level too far — outside the 'if', it would count EVERY character, not just vowels.",
        },
        "correct_notes": {
            0: "Pick a word to check.",
            1: "The set of characters considered vowels.",
            2: "Start a running count at 0.",
            3: "Loop through the word one character at a time.",
            4: "Check whether the current character is a vowel.",
            5: "If it is, add one to the count.",
            6: "Print the final vowel count.",
        },
    },
    {
        "name": "Reverse a Word",
        "description": "Build the reverse of a word by looping through it backwards",
        "target": [
            "w = \"hello\"",
            "rev = \"\"",
            "for i in range(len(w) - 1, -1, -1):",
            "  rev = rev + w[i]",
            "print(rev)",
        ],
        "distractors": [
            "  rev = w[i]",
        ],
        "explanations": {
            "  rev = w[i]": "Overwrites rev each time instead of building it up — only the last character survives.",
        },
        "correct_notes": {
            0: "Pick a word to reverse.",
            1: "Start with an empty string to build the result into.",
            2: "Loop over the indices from the last character down to the first.",
            3: "Append the character at the current index to the result.",
            4: "Print the fully-built reversed word.",
        },
    },
    {
        "name": "Elephant",
        "description": "An elephant starts at point 0 and wants to reach his friend's house at point x. Each step he can move forward by 1, 2, 3, 4, or 5 units (his choice). Find the minimum number of steps needed to reach exactly x.",
        "target": [
            "x = int(input())",
            "if x % 5 == 0:",
            "  print(x // 5)",
            "else:",
            "  print(x // 5 + 1)",
        ],
        "distractors": [
            "if x // 5 == 0:",
        ],
        "explanations": {
            "if x // 5 == 0:": "This only checks whether x is smaller than 5 (since integer division rounds down to 0 there) — it does NOT test whether x divides evenly by 5. The % operator is what's needed to check for an exact multiple.",
        },
        "correct_notes": {
            0: "Read the target coordinate x.",
            1: "Check whether x is an exact multiple of 5 using the remainder operator %.",
            2: "If it divides evenly, x // 5 full-length steps of 5 land exactly on x — no partial step needed.",
            3: "Otherwise, x isn't an exact multiple of 5...",
            4: "...so x // 5 whole steps get close, and one more (shorter) step is needed to cover the leftover distance.",
        },
    },
]


# ── Active problem (default: first) — changed by the game ────────────────────
_active_idx = 0

def get_problem(idx=None):
    global _active_idx
    if idx is not None:
        _active_idx = idx % len(PROBLEMS)
    return PROBLEMS[_active_idx]

def problem_count():
    return len(PROBLEMS)

# ── Flat exports for any module that wants the *current* problem directly ────
def _rebuild_flat(p):
    global TARGET_CODE, ALL_SNIPPETS, DISTRACTOR_EXPLANATIONS
    TARGET_CODE             = p["target"]
    ALL_SNIPPETS            = p["target"] + p["distractors"]
    DISTRACTOR_EXPLANATIONS = p["explanations"]

_rebuild_flat(PROBLEMS[0])
