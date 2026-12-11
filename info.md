# Build CodeCrew – A Private Competitive Coding & Learning Platform

Act as a senior full-stack developer, UI/UX designer and software architect.

Build a complete, functional, responsive web application called **CodeCrew**.

CodeCrew is a private coding education and competition platform where students can learn programming, solve coding challenges, execute code using an online compiler, participate in coding competitions and compete with their friends through a leaderboard.

The platform should combine the best aspects of LeetCode, HackerRank and modern learning platforms, while maintaining its own minimal and premium design identity.

IMPORTANT: Do not create just a static UI or frontend prototype. Build a fully functional application with a working backend, database, authentication, code execution integration, admin permissions and real data flow.

---

# 1. DESIGN PHILOSOPHY – VERY IMPORTANT

The entire application must follow a premium, minimal and clean design system.

Design inspiration:
- Linear
- LeetCode
- GitHub
- Vercel
- Modern developer tools

### Visual direction

- Premium dark theme as the default.
- Provide a light/dark theme switcher.
- Use black, charcoal, white and subtle blue accents.
- Use clean typography.
- Use generous spacing.
- Use subtle borders and shadows.
- Use smooth, lightweight animations.
- Use simple icons.
- Use consistent components throughout the application.
- Make the design responsive on desktop, tablet and mobile.

Avoid:
- Too many dashboard cards.
- Excessive gradients.
- Unnecessary animations.
- Too many colors.
- Giant headings.
- Excessive rounded boxes.
- Emojis everywhere.
- Overloaded pages.
- Unnecessary charts.
- Everything appearing on one screen.

### Most important UI rule

DO NOT put every platform feature on the dashboard.

Every major feature must have its own dedicated page.

Use a compact navigation sidebar on desktop and a suitable mobile navigation menu.

The sidebar should be collapsible.

The interface should feel lightweight, organized and professional.

---

# 2. PLATFORM NAVIGATION

Create the following navigation structure.

STUDENT NAVIGATION:

1. Dashboard
2. Learn
3. Problems
4. Practice IDE
5. Contests
6. Leaderboard
7. Community
8. My Profile
9. Settings

ADMIN NAVIGATION:

1. Dashboard
2. Problem Manager
3. Learning Content Manager
4. Test Case Manager
5. Student Management
6. Contest Manager
7. Analytics
8. Settings

Only authorized administrators should be able to access administrative features.

Do not display admin navigation to normal students.

---

# 3. AUTHENTICATION AND REGISTRATION

Create a complete authentication system.

### Registration page

Ask for:

- Full student name
- Email address
- Password
- Confirm password

Email must be unique.

Provide:
- Email verification.
- Secure password hashing.
- Login.
- Logout.
- Forgot password.
- Password reset.
- Session management.

Do not allow students to select their own admin role during registration.

### Private community access

Initially, CodeCrew should be a private friend-group platform.

New students should require an invitation code or administrator approval to join.

### First-time onboarding

After registration:

Ask the student:

"What programming language would you like to learn?"

Initially show:

- Python
- C
- C++
- Java
- JavaScript

Python should be the recommended starting option.

Allow students to select their preferred language.

Allow students to add other supported languages later from their profile/settings.

The database and application architecture must support adding new programming languages without redesigning the entire platform.

After completing onboarding, redirect the student to the dashboard.

---

# 4. STUDENT DASHBOARD

Create a clean, minimal dashboard.

The dashboard should provide a quick overview instead of displaying every available feature.

### Dashboard components

- Personalized welcome message.
- Current programming language.
- Problems solved.
- Total XP.
- Current coding streak.
- Current leaderboard position.
- Continue Learning section.
- One Daily Challenge.
- A compact recent activity section.
- A small friends leaderboard preview.

### Dashboard design example

At the top:

"Good evening, Madhav."

"Ready to solve something today?"

Below that, display only a few compact statistics:

- Problems Solved
- Total XP
- Current Streak
- Global Rank

Then display:

Continue Learning:
Show the student's current learning module and progress.

Daily Challenge:
Display one selected problem with a Start Challenge button.

Recent Activity:
Show the student's latest submissions or achievements.

Do not show the entire question bank or complete leaderboard here.

The dashboard must have plenty of whitespace and should never feel crowded.

---

# 5. PROBLEMS – CODING CHALLENGE PLATFORM

Create a dedicated Problems page similar to LeetCode.

Organize problems by categories.

### Initial categories

Python:
- Variables and Data Types
- Operators
- Conditional Statements
- Loops
- Number Problems
- Pattern Programming
- Arrays and Lists
- Strings
- Functions
- Recursion
- Searching
- Sorting
- Data Structures
- Algorithms

Support adding additional categories later.

### Difficulty levels

Easy – 10 XP

Medium – 20 XP

Hard – 30 XP

Allow administrators to customize the points.

### Problems page

Provide:

- Search problems.
- Filter by difficulty.
- Filter by topic.
- Filter by language.
- Filter by solved and unsolved.
- Sort by difficulty.
- Sort by newest.
- Display completion status.
- Display XP rewards.

Use a clean table or problem list, not oversized cards.

### Individual problem page

Every problem must include:

1. Problem title.
2. Difficulty.
3. XP reward.
4. Real-world case study.
5. Complete problem description.
6. Input format.
7. Output format.
8. Constraints.
9. Sample input.
10. Sample output.
11. Explanation.
12. Hints.
13. Related topics.
14. Test cases.

Every problem should have a corresponding online coding editor.

Students should be able to:
- Run their code.
- Provide custom input.
- View program output.
- Submit solutions.
- View compilation errors.
- View failed test cases.
- See accepted or rejected submission status.
- View their submission history.

Implement hidden test cases that are not visible to students.

The submission is accepted only when all required test cases pass.

---

# 6. ADMIN PANEL – MOST IMPORTANT MANAGEMENT FEATURE

Create a dedicated and secure Admin Panel.

The host or authorized admins must be able to manage the entire platform without manually modifying the database or source code.

Normal students must never have access to these features.

### A. Problem Manager

Create a dedicated page called Problem Manager.

At the top, provide:

+ Add New Problem

Clicking this should open a structured problem creation form.

### B. Add New Problem form

Include these fields:

Basic information:
- Problem title
- Problem slug
- Category/topic
- Programming language
- Difficulty
- XP points
- Tags
- Publication status

Problem content:
- Real-world case study
- Problem description
- Input format
- Output format
- Constraints
- Sample input
- Sample output
- Explanation
- Hints

Test cases:
- Public test cases
- Hidden test cases
- Expected outputs
- Time limit
- Memory limit

Reference solution:
- Reference solution code.
- Supported language.
- Optional explanation.

### C. Problem management actions

Administrators must be able to:

- Create problems.
- Edit problems.
- Delete problems.
- Archive problems.
- Duplicate problems.
- Save as draft.
- Publish problems.
- Unpublish problems.
- Modify difficulty.
- Change XP points.
- Add categories.
- Edit test cases.
- Add hints.
- Update reference solutions.

Add a confirmation dialog before destructive actions.

### D. Bulk problem upload

This feature is very important.

Allow administrators to upload multiple questions at once.

Support:
- JSON import.
- CSV import for supported problem fields.
- JSON export.

Create downloadable templates.

Before importing:
- Validate the uploaded file.
- Display a preview.
- Identify missing fields.
- Identify invalid test cases.
- Show import errors.
- Ask for confirmation before saving.

JSON should support complete problem records, including multiple nested test cases and reference solutions.

### E. Admin access management

Support three roles:

HOST:
- Full platform control.
- Create and remove admins.
- Manage students.
- Manage questions.
- Manage contests.
- Manage lessons.
- View analytics.
- Manage platform settings.

ADMIN:
- Create and edit questions.
- Manage test cases.
- Manage lessons.
- Manage contests.
- View student progress.
- Manage content.

STUDENT:
- Learn.
- Solve problems.
- Submit code.
- Join contests.
- View rankings.
- Participate in discussions.

Only the host should be able to grant host or admin privileges.

Implement role-based authorization on the backend for every protected action.

Never rely only on hiding frontend buttons.

### F. Student management

Admins should be able to:

- View registered students.
- Search students.
- View individual profiles.
- View student progress.
- Suspend accounts.
- Reactivate accounts.
- Manage invitation access.

---

# 7. ONLINE IDE AND COMPILER

Create a dedicated Practice IDE page.

It should feel similar to a lightweight VS Code experience.

### Editor

Use Monaco Editor.

Include:
- Syntax highlighting.
- Line numbers.
- Code indentation.
- Auto-completion.
- Theme support.
- Language selection.
- Code formatting where supported.
- Reset code.
- Clear editor.
- Full-screen editor.

### Initially support

Python.

Design the architecture so the following can be added later:

- C
- C++
- Java
- JavaScript

### IDE layout

Use a three-section layout:

LEFT:
- Language selector.
- Saved snippets.
- Previous sessions.

CENTER:
- Monaco code editor.

BOTTOM or RIGHT:
- Input panel.
- Output terminal.
- Errors.
- Execution status.

Provide:

- Run button.
- Clear button.
- Reset button.
- Save Code button.

Allow students to write and execute code without selecting a problem.

Allow code snippets to be saved and accessed later.

### Compiler integration

Integrate Judge0 CE or an equivalent isolated code execution service.

Code execution must happen through a secure backend integration.

Never use Python exec() or unrestricted shell execution on the application server.

Protect API credentials.

Implement:
- Execution time limits.
- Memory limits.
- Output limits.
- Submission status polling.
- Error handling.
- Rate limiting.
- Secure handling of submitted code.

The system must distinguish between running code with custom input and submitting a solution against hidden test cases.

---

# 8. LEARNING SECTION

Create a separate Learn page.

This section should work like an interactive programming course.

Initially provide a complete Python learning path.

### Python course modules

1. Introduction to Python.
2. Variables and Data Types.
3. Operators.
4. Conditional Statements.
5. Loops.
6. Number Programs.
7. Pattern Programming.
8. Lists and Arrays.
9. Strings.
10. Functions.
11. Recursion.
12. Searching and Sorting.
13. Dictionaries and Sets.
14. Stacks and Queues.
15. Data Structures and Algorithms.

### Every lesson should include

- Topic explanation.
- Simple examples.
- Code snippets.
- Step-by-step breakdown.
- Common mistakes.
- Short quizzes.
- Practice questions.

### Interactive practice

Provide an embedded coding playground inside lessons.

Students should be able to:
- Modify example code.
- Execute code.
- View output.
- Reset code.
- Complete practice exercises.

Track lesson completion.

Display course progress.

Allow students to continue from where they stopped.

Design the learning system to support new programming languages in the future.

Only admins should be able to create or modify official learning content.

---

# 9. LEADERBOARD

Create a dedicated Leaderboard page.

It should show the performance of registered students.

### Ranking system

Display:

- Rank.
- Student name.
- Profile avatar or initials.
- Problems solved.
- Total XP.
- Current streak.

### Leaderboard filters

- Daily.
- Weekly.
- Monthly.
- All-time.

Allow students to view their personal ranking.

### Scoring system

Easy problem: 10 XP.

Medium problem: 20 XP.

Hard problem: 30 XP.

Admins can customize points.

Award XP only once for the first accepted solution to a problem.

Repeated submissions must not generate duplicate XP.

Store scoring events in the database so rankings can be calculated reliably.

Include contest-specific scoring separately from normal problem-solving XP.

---

# 10. STUDENT PROFILE

Create a dedicated profile page.

Include:

- Student name.
- Email.
- Profile avatar or initials.
- Preferred programming language.
- Additional selected languages.
- Total XP.
- Current rank.
- Problems solved.
- Easy/Medium/Hard breakdown.
- Learning progress.
- Coding streak.
- Recent submissions.
- Achievements.
- Contest history.

Allow students to change their profile information and preferred programming languages.

---

# 11. GAMIFICATION AND ACHIEVEMENTS

Make learning fun without cluttering the interface.

Implement:

### Achievement badges

- First Problem Solved.
- 10 Problems Solved.
- 50 Problems Solved.
- 100 Problems Solved.
- 7-Day Coding Streak.
- 30-Day Coding Streak.
- First Contest Completed.
- Problem Master.

Award badges automatically when their conditions are met.

Display unlocked achievements in the student profile.

---

# 12. DAILY CHALLENGE

Implement a Daily Coding Challenge.

Every day, select one problem from the question bank.

Display it on the dashboard and in a dedicated challenge view.

Features:
- Daily challenge description.
- Difficulty.
- XP bonus.
- Countdown to the next daily challenge.
- Completion status.
- Daily challenge history.

Prevent students from receiving duplicate completion rewards.

---

# 13. WEEKLY CODING CONTESTS

Create a dedicated Contests page.

Students should be able to participate in competitions with friends.

### Contest features

- Contest title.
- Description.
- Start date and time.
- End date and time.
- Duration.
- Number of problems.
- Difficulty levels.
- Contest leaderboard.
- Submission history.

Admin features:
- Create contests.
- Add problems.
- Schedule contests.
- Start and end contests.
- Edit contest details.
- View participants.

Students should be able to:
- Register for upcoming contests.
- Participate in active contests.
- Submit solutions.
- View contest rankings.
- Review previous contests.

Use server-side time validation so students cannot submit contest entries after the contest deadline.

---

# 14. FRIENDS AND COMMUNITY

Create a Community section.

### Friends activity feed

Show activities such as:
- A friend solved a problem.
- A friend completed a learning module.
- A friend unlocked an achievement.
- A friend participated in a contest.

### Discussion system

Allow students to:
- Ask questions.
- Discuss problems.
- Share approaches.
- Post hints.
- Comment on discussions.

Do not reveal official hidden test cases or reference solutions through discussions.

Add basic moderation tools for admins.

---

# 15. NOTIFICATIONS

Implement an in-app notification system.

Notifications may include:

- New daily challenge.
- New contest announced.
- Contest starting soon.
- Achievement unlocked.
- Friend activity.
- Admin announcements.

Provide a notification dropdown and a dedicated notification history.

Allow students to mark notifications as read.

---

# 16. SETTINGS

Create a separate Settings page.

Include:
- Edit profile.
- Change password.
- Preferred language.
- Add or remove supported languages.
- Dark/light theme.
- Notification preferences.
- Account settings.

---

# 17. DATABASE DESIGN

Use a properly structured relational database.

Create tables for:

1. Users.
2. Roles and permissions.
3. Languages.
4. User languages.
5. Invitations.
6. Problems.
7. Problem categories.
8. Problem tags.
9. Public test cases.
10. Hidden test cases.
11. Reference solutions.
12. Submissions.
13. XP transactions.
14. Achievements.
15. User achievements.
16. Lessons.
17. Lesson progress.
18. Daily challenges.
19. Contests.
20. Contest participants.
21. Contest submissions.
22. Discussions.
23. Comments.
24. Notifications.
25. Activity feed.

Use appropriate foreign keys, indexes, uniqueness constraints and relationships.

Never store passwords in plain text.

Never expose hidden test cases or private reference solutions through student-facing APIs.

Use database migrations instead of relying on manually editing database tables.

---

# 18. INITIAL QUESTION BANK

Populate the application with at least 30–50 properly written Python problems.

Include these topics:

Number problems:
- Even or Odd.
- Prime Number.
- Palindrome Number.
- Armstrong Number.
- Perfect Number.
- Strong Number.
- Reverse a Number.
- Sum of Digits.
- Count Digits.
- Fibonacci Series.

Pattern programming:
- Square Pattern.
- Right Triangle.
- Inverted Triangle.
- Number Triangle.
- Pyramid Pattern.

Arrays and Lists:
- Reverse an Array.
- Find Largest Element.
- Find Second Largest Element.
- Remove Duplicates.
- Sort an Array.
- Find Missing Number.
- Find Duplicate Elements.

Strings:
- Reverse a String.
- Palindrome String.
- Count Vowels.
- Character Frequency.
- Anagram Checker.

Problem Solving:
- Two Sum.
- Binary Search.
- Linear Search.
- Balanced Parentheses.
- Maximum Subarray Sum.

Every seeded problem must contain:
- A realistic case study.
- Complete problem description.
- Input format.
- Output format.
- Constraints.
- Sample test cases.
- Hidden test cases.
- Difficulty.
- XP reward.
- Hints.
- Reference solution.

Do not create questions with missing test cases or placeholder descriptions.

Make the question bank expandable through the Admin Panel.

---

# 19. TECHNOLOGY STACK

Use an affordable and maintainable technology stack.

Frontend:
- HTML5.
- CSS3.
- JavaScript.
- Tailwind CSS.
- Monaco Editor.
- Chart.js where charts are genuinely useful.

Backend:
- Python.
- Flask.
- REST API architecture.

Database:
- SQLite for local development.
- PostgreSQL for production deployment.

Authentication:
- Secure password hashing.
- Server-side session management.
- Email verification support.

Code execution:
- Judge0 CE integration.

Architecture must be modular.

Keep frontend, backend, database models, authentication, compiler integration and administrative services organized separately.

Avoid unnecessary paid APIs.

Use environment variables for secrets and configuration.

Prepare the project for deployment with frontend/backend configuration appropriate to the chosen hosting architecture.

---

# 20. SECURITY AND RELIABILITY

Implement:

- Secure authentication.
- Role-based access control.
- Password hashing.
- Input validation.
- CSRF protection where applicable.
- Rate limiting.
- Secure session cookies.
- SQL injection prevention.
- Secure code execution.
- API authorization.
- Server-side score validation.
- Hidden test case protection.
- Error logging.
- Database backups and migration support.

Never trust scores submitted by the frontend.

All XP calculations must be performed and validated on the backend.

---

# 21. USER EXPERIENCE REQUIREMENTS

The application must be easy for beginners to understand.

Use:
- Clear labels.
- Simple navigation.
- Helpful error messages.
- Loading indicators.
- Empty states.
- Success messages.
- Confirmation dialogs.
- Responsive layouts.

Do not make users navigate through unnecessary steps.

Every feature must have proper navigation and a working interface.

The dashboard must remain minimal even when the application contains hundreds of questions, multiple languages and many users.

Do not place all features on the dashboard.

---

# 22. DEVELOPMENT AND DELIVERY INSTRUCTIONS

Build the application in a structured manner.

First, establish:
1. Project architecture.
2. Database schema.
3. Authentication and roles.
4. Design system.
5. Navigation and layout.

Then implement the application modules.

Do not skip backend functionality to make the UI look complete.

Do not use fake compiler responses, fake submissions or hardcoded leaderboard scores.

Use actual database records.

Use clear sample/demo data only where necessary, and distinguish it from real users' data.

Test the important workflows:

STUDENT:
- Register.
- Verify email.
- Log in.
- Select programming language.
- Learn a topic.
- Run code.
- Solve a problem.
- Submit code.
- Receive XP.
- Check leaderboard.
- Join a contest.

ADMIN:
- Log in.
- Open Admin Panel.
- Create a problem.
- Add public and hidden test cases.
- Save as draft.
- Publish.
- Edit a problem.
- Import multiple problems.
- Manage students.
- Create a contest.
- View analytics.

Verify that a normal student cannot access admin endpoints or hidden test cases.

### Final deliverables

Provide:
- Complete working source code.
- Organized folder structure.
- Database migrations.
- Initial question bank.
- Admin setup instructions.
- Environment variable example file.
- Installation instructions.
- Local execution instructions.
- Deployment instructions.
- README documentation.

The result should be a polished, working application, not merely a frontend demonstration.

**Final design priority:**

CodeCrew should feel like a premium developer product.

Keep the interface minimal, fast, spacious and intuitive. Make every major feature accessible through its own dedicated page. Prioritize a clean dashboard, a powerful problem-solving experience, an easy-to-use admin problem manager and a reliable online compiler.

Build for long-term expansion without making the first version unnecessarily complicated.