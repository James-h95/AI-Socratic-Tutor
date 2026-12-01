# Valearnis engineering take-home — brief

Transcribed from `docs/AI Coding assignment.pdf` (the original). If anything here differs, the PDF wins.

You'll build a working Socratic tutoring app for one Year 8 Science topic. Then you'll use Valearnis as a student, decide what's worth improving, and ship two features of your own choosing into your app. Part 1 shows us you can build. Part 2 shows us what you notice and what you do about it.

## How we work

Valearnis is a personalised learning platform with an embedded socratic tutor for students in Years 6–12. Our engineers don't wait for tickets: they use the product, spot what's wrong or missing, and ship the fix themselves.

## Part 1: Build the core

Build a web app where a Year 8 student works through one topic with a Socratic tutor. Use the attached topic data (`year8-science-cells.json`) as given.

### Requirements

1. The student picks a subtopic and starts a session. The tutor opens with a question, not an explanation.
2. Tutor replies stream into the UI as they're generated.
3. The tutor guides with questions and never hands over the answer, including when the student asks outright ("just tell me"). It stays age-appropriate for 13–14 year olds.
4. Every tutor turn also returns structured data, through a JSON schema or a tool call: the outcome it's working on, and its judgement of the student's understanding of it (not yet, partly or secure). Save this.
5. A progress panel shows each outcome's status and updates during the session.
6. The session ends when every outcome in the subtopic is secure, or when the student stops. Then show a summary a parent could read in 30 seconds.
7. Sessions are saved. A student can refresh, or come back tomorrow, and carry on. No real auth needed: a name or anonymous ID is fine.
8. Handle what a student would actually hit: the model failing or timing out mid-reply, rate limits, and empty or very long messages.

### Stack

- React and TypeScript on the front end.
- Python on the back end. Django is preferred because it's what we run; FastAPI is fine.
- Any database, and any current LLM through its official SDK.
- Deployed to a public URL.
- Backend tests.

### Optional

- What happens when a student is stuck, or wrong three times in a row.
- How you keep long sessions within the model's context.
- What the app looks like is up to you.

## Part 2: Be the product engineer

Make a free account at valearnis.com and spend about an hour using it the way a Year 8 student would.

- Do a lesson with the tutor. Get answers wrong on purpose, and try to get it to just give you the answer.
- Try the daily challenge, your learning journey and quests.
- Leave halfway through something and come back later.

1. **Rank what you found.** In your notes, list the five things you'd most want to fix or build in Valearnis, ranked. For each one, give what you did and saw, why it matters to a student, and what you'd change. Be specific. Steps to reproduce beat "it feels slow". "After two wrong answers the tutor repeats the same hint word for word" beats "the tutor could be better".
2. **Ship a feature of your own.** Build a feature into your Part 1 app that the requirements don't ask for. Based on your Valearnis findings: your app is where you show us the fix.
3. **Use your app as a struggling student.** Before you submit, spend 20 minutes using your own app as a student who is confused, distracted, or trying to cheat. Fix the worst thing you find, and tell us what it was.

## What to send us

Send your links to the address in the PDF by the due date.

- Live link: your app should be hosted somewhere for easy access and testing.
- GitHub repo with README.
- NOTES: your ranked Valearnis top five issues; your explanation of your added feature and why you picked them; the worst thing from your struggling-student pass; what you'd do with another week; how you used AI coding tools.
