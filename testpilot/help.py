"""Questions and answers about TestPilot. The help page, the companion and the AI all read these."""

HELP: list[tuple[str, str, str]] = [
    (
        "start",
        "What does TestPilot do?",
        "It runs your Python code with hundreds of inputs and watches what happens. It asks you about results that look wrong, and turns your answers into pytest tests.",
    ),
    (
        "start",
        "I am new to testing. What is a test?",
        "A test is a small automatic check. It calls your code with known values and compares the result with the right one. If someone changes the code later and the result is no longer right, the test fails and tells you before your customers do.",
    ),
    (
        "start",
        "How do I start without any code?",
        "Choose a sample on the home page. Pay and invoices is a good first one, because its rules are easy to judge without reading code. Answer the questions, check the strength, then look at the tests.",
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
        "work",
        "Who is it for at work?",
        "Anyone who depends on rules inside Python code. Developers get tests, testers get the unusual cases, reviewers see what an update really changes, analysts check their calculations, and business experts decide what is right without reading code.",
    ),
    (
        "work",
        "Which companies can use it?",
        "Any company with rules in Python: prices, fees, pay, limits, approvals, scores or data cleaning. That is common in finance, retail, insurance, logistics and software. It is less useful when the work is mostly web pages, or in another language.",
    ),
    (
        "work",
        "What if I do not know the answer?",
        "Press Ask a colleague. It copies the question in plain words, ready to paste into an email or a chat. Choose Not sure for now, and come back when you have the answer.",
    ),
    (
        "work",
        "Can I share this with someone who does not code?",
        "Yes. On the Tests page, download the plain-language report. It lists each open decision as a sentence with room for an answer, and it can be printed or saved as a PDF.",
    ),
    (
        "work",
        "Does it replace testers?",
        "No. It takes over trying hundreds of values, and leaves the judgment to people. It does not click through screens, check how something looks, or know what customers expect.",
    ),
    (
        "work",
        "Can I use it with my company's code?",
        "Ask your company first, as with any tool. On this website the code stays in your browser, unless you use an AI button. For private repositories, use the command line tool or the GitHub Action, which run where your code already is.",
    ),
    (
        "work",
        "Can my team work together in it?",
        "Not live. There are no accounts, and your work is saved in your own browser. Teams share the test files, the report, and the comment on the pull request.",
    ),
    (
        "work",
        "Does it cost anything?",
        "The website is free to use for your own work and your company's. There is no account and no paid plan.",
    ),
    (
        "work",
        "Is it enough for an audit or a certification?",
        "No. The tests and the report can support a review, because they show which cases were tried and what a person decided. TestPilot itself is not certified for any standard.",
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
