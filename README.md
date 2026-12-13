# Access Check

Opens a web page, looks for accessibility problems and explains each one in plain words: what is wrong, who it affects and how to fix it. Every check is kept, so you can see a page get better.

> **This is a portfolio project, and no automatic check finds everything.** A program can see that an image has no description, but not whether a description makes sense. A score of 100 means that these checks found nothing. It is not a certificate.

![A report: numbered markers on a screenshot of the page, next to the list of problems and fixes](docs/screenshots/report-markers.webp)

## Features

- 13 checks, most of them based on WCAG 2.2 level A and AA, such as image descriptions, form labels, contrast, headings and target size
- A screenshot of the page with a numbered marker on each problem, linked both ways with the list
- For every problem: who is affected, how to fix it, and code before and after
- For low contrast: the closest colour that has enough of it
- "Needs a human check" for everything the program cannot decide, such as text on a photo
- A score, and the change since the last check of the same page
- A history with search, and a contrast tool for trying out two colours

The site is made to pass its own checks: all six of its pages score 100. It works from 320 px wide, with a keyboard and at 200% zoom.

| Home | Contrast tool |
| --- | --- |
| ![Home page with the address field and recent checks](docs/screenshots/home.webp) | ![Contrast tool with two colours, the ratio and a suggested colour](docs/screenshots/contrast.webp) |
| **What we check** | **A report on a phone** |
| ![List of checks with an explanation, and how the score works](docs/screenshots/rules.webp) | <img src="docs/screenshots/report-phone.webp" alt="Top of a report on a phone with the score" width="260"> |

The page in the report is the [Before and After Demonstration](https://www.w3.org/WAI/demos/bad/) of the W3C, which is inaccessible on purpose.

## Stack

| Part | Used | Why |
| --- | --- | --- |
| Frontend | Angular, TypeScript | Routing, forms and HTTP come from one framework; signals keep the state of a page simple |
| Styling | Bootstrap, SCSS | Bootstrap's grid and base, with its variables changed to this design |
| Backend | Python, FastAPI | Checks what comes in, and writes its own API documentation |
| Browser | Playwright with Microsoft Edge | A real browser works out colours, sizes and positions as people see them |
| Database | MongoDB | A report is one document that is always read as a whole |

## Run it on Windows

You need [Python](https://www.python.org/downloads/) 3.14, [Node.js](https://nodejs.org) 22.12 or newer in version 22, or 24 and up, and [MongoDB](https://www.mongodb.com/try/download/community) running on its usual port, 27017. Microsoft Edge is already part of Windows. The commands are for PowerShell and start in the project folder.

### The first time

**1. Set up the backend.**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

The settings in `backend/.env` work as they are.

**2. Set up the frontend** in a second window.

```powershell
cd frontend
npm ci
```

### Every day

**1. Start the backend.** Leave the window open.

```powershell
cd backend
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

**2. Start the frontend** in a second window.

```powershell
cd frontend
npm start
```

Open <http://localhost:4200> and type an address, for example `www.w3.org/WAI/demos/bad/before/home.html`. Press Ctrl+C in both windows to stop.

The API describes itself at <http://localhost:8000/api/docs>.

**To check a site on your own computer,** set `ALLOW_LOCAL_SITES=true` in `backend/.env`, restart the backend and type the whole address, such as `http://localhost:3000`. Never turn this on where other people can reach the app.

## Tests

```powershell
# in backend; needs MongoDB and Edge, and uses its own database, access_check_test
.venv\Scripts\python -m pytest                  # takes several minutes
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m ruff format --check .

# in frontend
npm test -- --watch=false                       # components, with a fake API
npm run lint
npm run build                                   # checks the types as well
```

## How a check works

1. The website sends the address to the API. The API saves the check as "queued" and answers at once.
2. A background worker takes one check at a time. It opens the page in Edge, without a window.
3. A small script, `snapshot.js`, collects facts about the page: elements, names, colours, sizes and positions. It decides nothing.
4. Each rule is a small Python function that reads those facts and returns what it found.
5. The report and the screenshot are saved. Meanwhile the website asks every 1.5 seconds whether the check has finished.

### The score

A page starts with 100 points. Each kind of problem takes points away:

```
points = weight × log2(1 + number of elements)
```

The weight is 10 for critical, 6 for serious and 3 for moderate problems. One element costs the weight once, three cost it twice and seven cost it three times, so one mistake that is repeated all over a page does not hide everything else. The score never goes below 0, and findings that need a human check cost nothing.

## Project structure

```
backend/
  app/
    routes/          the addresses of the API
    rules/           one file per check
    addresses.py     which addresses may be opened
    proxy.py         the filter between the browser and the internet
    scanner.py       opens the page in Edge
    snapshot.js      collects the facts about the page
    worker.py        takes the waiting checks one by one
    report.py        turns findings into a report with a score
    store.py         reads and writes MongoDB
  tests/
frontend/
  src/
    app/
      pages/         one folder per screen
      shared/        parts that several screens use
      layout/        header and footer
      core/          API calls, data types and focus handling
    styles/          Bootstrap settings, colours and type
docs/screenshots/
```

## Key decisions

**The browser cannot reach private addresses.** Anybody can type an address, and the server opens it. Without protection, somebody could use it to look at a router or at other programs on the same network. Checking only the typed address is not enough, because a page can redirect or load things from somewhere else. So all traffic of the browser goes through a small proxy. For each connection it looks up the name, refuses if any answer is a private address, and connects to exactly the address it checked. If the proxy does not work, the check fails. It never goes around it.

**The checked page is not trusted.** The script that collects the facts runs in a separate world inside the browser, where the page's own code cannot change it. Code from the page is stored and shown as plain text. Each check has limits for time and data (30 seconds to load, 20 to examine, 30 MB), and one visitor can start 10 checks a minute.

**A wrong alarm is worse than a missed problem.** When the program is not sure, it says so under "Needs a human check".

**The rules are written for this project.** Ready-made engines know more rules. Small functions of our own are easier to read, test and explain.

## Known limits

- It checks one page at a time, in a window 1280 px wide, as it looks after loading. It does not sign in, click or open menus.
- It does not check what is inside frames (`iframe`), text and links inside drawings (SVG), the clickable areas of image maps, or text further down in boxes that scroll on their own.
- The screenshot shows at most the first 4,000 pixels of a page. Problems below that are in the list, without a marker.
- Pages change, and slow sites sometimes do not answer in time, so two checks of the same page can differ.
- There are no accounts. Everyone who uses the same installation sees and can delete the same history.
- The proxy knows private addresses by their number. It cannot recognise devices of your own network that have a public address, such as some IPv6 devices or the outside address of the router.
- It is made to run on your own computer. Going online would need at least HTTPS, accounts, a firewall around the backend, a size limit for requests and the usual security headers.
- It has been tried only on Windows with Microsoft Edge.
