# 🎓 AI Personal College Assistant

A chatbot that helps with college life: it explains topics, answers questions from your notes,
keeps track of your classes and deadlines, and writes study plans.

Built with Python, Streamlit, SQLite and the Groq API.

## Features

- **Chat:** ask about any topic. Chats are saved, so you can reopen them later.
- **Documents:** upload notes and ask questions about them. Works with PDF, Word, PowerPoint,
  images, and text or code files.
- **Timetable:** save your weekly classes. Overlapping classes are blocked.
- **Tasks:** track assignments and exams with due dates and priorities.
- **Chat actions:** write "add my DBMS assignment, due Monday" and the chat saves it.
- **Study planner:** get a weekly or exam revision plan based on your classes, tasks and notes,
  and download it.
- **Deadline reminder:** the home page shows overdue tasks and those due in the next 3 days.

## Setup (Windows PowerShell)

You need [Python](https://www.python.org/downloads/) 3.12 or newer and a Groq API key from
[console.groq.com](https://console.groq.com/keys).

1. Download the project:

   ```powershell
   git clone https://github.com/Dikshasingh681/AI_Personal_College_Assistant.git
   cd AI_Personal_College_Assistant
   ```

2. Create a virtual environment and install the libraries:

   ```powershell
   python -m venv venv
   venv\Scripts\Activate
   pip install -r requirements.txt
   ```

3. Create a file named `.env` in the project folder and add your key:

   ```
   GROQ_API_KEY=your_key_here
   ```

   Never share this file. Git already ignores it.

4. Start the app:

   ```powershell
   streamlit run app.py
   ```

   It opens at http://localhost:8501. Next time, you only need `venv\Scripts\Activate` and this step.

On Mac or Linux, activate with `source venv/bin/activate` instead.

### Optional settings

Add these to `.env` to use other Groq models. The defaults are in `core/config.py`.

| Setting | Used for |
|---|---|
| `GROQ_MODEL` | Chat and study plans |
| `GROQ_VISION_MODEL` | Questions with an image attached |

## How it works

The pages only handle the display. The real work happens in `core/`.

```
app.py                     Chat and deadline reminder (home page)
pages/
  1_Documents.py           Upload and delete notes
  2_Timetable.py           Weekly classes
  3_Tasks.py               Assignments, exams and deadlines
  4_Study_Planner.py       Create and download study plans
core/
  config.py                Settings and folder paths
  database.py              All reading and writing of the database
  documents.py             Reads files and picks the parts that match a question
  tools.py                 Actions the AI can take, such as adding a task
  llm.py                   Talks to the AI
data/                      Your database and uploaded files (created by the app)
```

## Your data

Chats, tasks, classes and files are saved in `data/` on your computer, which Git ignores.
To answer you, the app sends Groq your messages, plus the parts of your files, tasks and
timetable that it needs.

## Limits

- A file can be up to 32 MB, and you can attach one image at a time.
- For long files, the AI sees only the parts that best match your question.
- Scanned PDFs have no text to read. Upload photos of the pages instead.
- Groq limits how much you can use per minute. If you see a limit message, wait a minute.
- The AI can make mistakes, so check important answers and study plans.
