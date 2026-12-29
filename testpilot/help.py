"""Questions and answers about TestPilot. The help page, the companion and the AI all read these."""

HELP: list[tuple[str, str, str]] = [
    (
        "start",
        "What does TestPilot do?",
        "It runs your Python code with hundreds of inputs and watches what happens. It asks you about results that look wrong, and turns your answers into pytest tests.",
    ),
    (
        "start",
        "Why does it ask me questions?",
        "Running code shows what it does, but not what you meant. Only you know whether a discount above 100 percent should be allowed. A yes becomes a test. A no becomes a bug, with a test that fails until it is fixed.",
    ),
    (
        "start",
        "Which code can it test?",
        "Python functions and methods that work on values they are given. Code that needs the network, files, the clock or random numbers is skipped, and TestPilot suggests how to make it testable.",
    ),
    (
        "start",
        "Can I use code that imports other packages?",
        "Yes. On this website, packages outside the standard library are replaced by stand-ins, and functions that really use one are skipped. The command line tool uses the packages you have installed.",
    ),
    (
        "results",
        "What is a planted bug?",
        "A small change to your code, such as > instead of >=. TestPilot makes one change at a time and runs the examples again. If no example notices, that kind of mistake could slip through.",
    ),
    (
        "results",
        "What does the strength number mean?",
        "It is the share of planted bugs that your examples catch. Bugs that made no difference for any input TestPilot tried are listed, but not counted.",
    ),
    (
        "results",
        "What are the reasons to ask?",
        "Fixed rules, not AI. Examples are a crash nothing prepares for, a price below zero, an input that gets changed, a limit that the description and the code treat differently, or a second call that gives another answer.",
    ),
    (
        "results",
        "What is the picture of a function?",
        "It shows the result for a grid of inputs. Each color is a different way through the code, so cliffs and gaps are easy to spot. Test pilots call the known region of an aircraft its envelope.",
    ),
    (
        "requests",
        "How do pull requests work?",
        "TestPilot downloads the old and the new version of the changed files, runs both with the same inputs, and shows where the answers differ. It works with public GitHub repositories here, and with any repository through the command line or the GitHub Action.",
    ),
    (
        "privacy",
        "Where does my code run?",
        "In your own browser. The Python engine is downloaded once and runs there, so your code is not uploaded.",
    ),
    (
        "privacy",
        "When does code leave my browser?",
        "Only when you press an AI button or ask the companion something it cannot answer itself. Then the function, its results and your question go to Google Gemini.",
    ),
    (
        "ai",
        "What does the AI do?",
        "Three optional things. It reads a description and suggests calls worth trying, it suggests a fix for a bug you confirmed, and it answers open questions. Every suggestion is run before you see it as a result.",
    ),
    (
        "ai",
        "Can the AI decide what is right?",
        "No. If the AI expects another result than the code gives, that becomes a question for you. A suggested fix is only called working when every settled example passes.",
    ),
    (
        "limits",
        "Does it find every bug?",
        "No. It finds results that look odd and places where versions differ. A result that is wrong but looks ordinary needs you, or a clear description of what the function should do.",
    ),
    (
        "limits",
        "Is it safe to run any code?",
        "On this website the code runs inside the browser's own sandbox. The command line tool blocks common side effects, such as deleting files, but it is not a jail. Only use it on code you trust.",
    ),
]
