Use the two prompts below as one complete development task.

Execute them in this order:

**Phase 1:** Inspect the existing CodeCrew project and implement the Aptitude Arena architecture, dashboard, question engine, practice modes, AI assistant and other features described in the development prompt.

**Phase 2:** Integrate the complete Quantitative Aptitude, Logical Reasoning and Verbal Ability syllabus described in the syllabus prompt. Populate the topic structures, explanations and verified starter questions.

**Phase 3:** Connect the syllabus to the development features. Ensure topic practice, progress tracking, mock tests, daily challenges and AI assistance work together.

**Phase 4:** Test the complete implementation and deploy the updated changes to a staging/preview environment.

Important:
- Do not upload or push anything to GitHub.
- Do not create commits.
- Do not overwrite the existing production website.
- Deploy only after both phases are implemented.
- Give me the preview URL so I can test the complete feature.

Do not stop after creating the UI. Implement working functionality and report anything incomplete.

# CODECREW – APTITUDE ARENA DEVELOPMENT

Act as a senior full-stack developer and UI/UX engineer. I want you to implement a complete Aptitude Arena module inside my existing CodeCrew website.

## 1. First, understand the existing project

Before modifying anything:

- Inspect the entire existing project structure.
- Understand the frontend, backend, database, authentication, routing and existing UI components.
- Identify the current deployment configuration.
- Understand the existing design system and follow it.
- Check which features are already implemented.

**Important:** The CodeCrew website is already developed. Do not rebuild the website from scratch. Do not remove, damage or unnecessarily modify any existing functionality.

Implement the Aptitude Arena as an additional feature that integrates naturally with the existing website.

## 2. Main objective

Build an interactive placement aptitude preparation platform covering three major sections:

1. Quantitative Aptitude
2. Logical Reasoning
3. Verbal Ability

The platform should help students prepare for placement assessments, particularly common TCS and Deloitte aptitude and verbal question styles.

The syllabus and topic structure will be provided separately. Make the application data-driven so topics and questions can be added or updated without rewriting frontend components.

## 3. Aptitude Arena dashboard

Create a professional dashboard containing:

- Total questions attempted.
- Overall accuracy percentage.
- Current daily practice streak.
- Total points earned.
- Completed topics.
- Topic-wise performance.
- Weak topics that need improvement.
- Recent practice activity.
- Daily challenge.
- Continue learning section.

Provide three prominent category cards:

- Quantitative Aptitude
- Logical Reasoning
- Verbal Ability

Each card should display topic completion, questions attempted and progress.

## 4. Topic-based learning

When a student opens a category:

- Display all available topics.
- Organize topics into appropriate subtopics.
- Show difficulty and progress.
- Allow students to open individual topics.
- Provide practice questions for each topic.
- Include Easy, Medium and Hard difficulty levels.
- Display completed and pending topics.

Each topic should have:

1. Short concept explanation.
2. Important formulas or rules, wherever applicable.
3. Solved examples.
4. Practice questions.
5. Answers with explanations.
6. Topic completion tracking.

## 5. Practice question engine

Build a proper question-solving interface.

Required functionality:

- Multiple-choice questions.
- Numerical-answer questions wherever appropriate.
- Four options for standard MCQs.
- Next and Previous navigation.
- Question number navigation.
- Mark for Review.
- Clear Answer.
- Submit button.
- Timer for timed practice.
- Question progress indicator.

After submission, display:

- Correct or incorrect status.
- Correct answer.
- Detailed explanation.
- Explanation of the correct approach.
- A short tip or shortcut wherever applicable.

Do not reveal the correct answer before submission in normal practice or test mode. Provide hints only through the dedicated hint feature.

## 6. Mock tests

Create the following test modes:

**Topic Practice**
Students can practise one selected topic without pressure.

**Sectional Test**
Students can attempt questions from one complete section.

**Mixed Aptitude Test**
Questions from all three sections should be mixed.

**Timed Mock Test**
Include a countdown timer, question navigation, review functionality and final submission.

After every test, show a performance report:

- Total questions.
- Correct answers.
- Incorrect answers.
- Unattempted questions.
- Accuracy.
- Time taken.
- Section-wise performance.
- Recommended topics for revision.

Allow students to review every question after completing the test.

Keep test duration and question count configurable rather than assuming a fixed official TCS or Deloitte exam pattern.

## 7. Daily engagement and gamification

Make CodeCrew interesting enough that students want to practise every day.

Implement:

- Daily aptitude challenge.
- Daily practice streak.
- Points for completing practice sessions.
- Achievement badges.
- Weekly progress.
- Personal best scores.
- Practice reminders inside the dashboard.
- Leaderboard, provided it can use genuine user performance data.

Avoid awarding points for repeatedly submitting the same questions without meaningful practice.

The daily challenge should update based on the available question bank and should not become permanently unavailable after one incorrect attempt.

## 8. AI learning assistant

Integrate an AI-powered learning assistant into Aptitude Arena, provided the existing project architecture supports it.

The assistant should help students understand concepts rather than simply give answers.

Required capabilities:

- Explain a question in simple language.
- Give a hint without immediately revealing the answer.
- Explain why an option is incorrect.
- Show a step-by-step solution.
- Explain shortcuts for quantitative questions.
- Clarify grammar rules for verbal questions.
- Explain logical reasoning approaches.
- Allow students to ask follow-up questions.

The AI should be context-aware and understand which question and topic the student is currently practising.

Important requirements:

- Prefer free-tier or low-cost API options.
- Never hard-code API keys.
- Store secrets in environment variables.
- Implement reasonable rate limiting.
- Do not make the entire Aptitude Arena dependent on an AI API.
- Provide explanations from stored question data when AI is unavailable.
- Do not display fake AI-generated responses when the API fails.

If AI integration is not currently configured, create a clean service interface and leave the feature gracefully disabled until valid credentials are configured.

## 9. Database and backend

Use the existing backend and database architecture.

Store data properly rather than hard-coding question lists in frontend components.

The database should support:

- Categories.
- Topics and subtopics.
- Questions.
- Options.
- Correct answers.
- Detailed explanations.
- Difficulty levels.
- User attempts.
- Test results.
- Topic progress.
- Daily challenges.
- Streaks and points.
- Achievements.

Create suitable migrations and seed data.

Do not delete existing database records or reset production data.

Make the system easy to expand when new topics and questions are added.

## 10. UI/UX requirements

Follow the existing CodeCrew design language.

The Aptitude Arena should feel like a modern, premium learning platform.

Requirements:

- Clean and professional layout.
- Consistent typography.
- Proper spacing.
- Responsive desktop, tablet and mobile layouts.
- Smooth but subtle animations.
- Interactive hover states.
- Clear progress indicators.
- Attractive question interface.
- Useful empty, loading and error states.
- Accessible colour contrast.
- Proper mobile navigation.
- No unnecessary boxes, clutter or excessive animations.

Do not redesign unrelated pages.

## 11. Performance and reliability

- Optimize database queries.
- Avoid unnecessary API calls.
- Implement pagination where appropriate.
- Ensure user-specific progress is stored correctly.
- Handle errors gracefully.
- Validate answers and submissions on the backend.
- Prevent duplicate submissions from incorrectly increasing points.
- Protect authenticated user data.
- Do not introduce unnecessary paid services.

The platform should be designed to work within reasonable free-tier hosting limits.

## 12. Testing and deployment – VERY IMPORTANT

I need to test these changes through a deployed preview.

**GitHub restriction:**

- Do NOT upload the changes to GitHub.
- Do NOT push code to GitHub.
- Do NOT create commits.
- Do NOT merge branches.
- Do NOT upload the project as a new repository.
- Do NOT overwrite or modify the existing GitHub repository.
- Do not discard any existing uncommitted changes.

Keep all development changes in the current local workspace.

**Deployment requirement:**

1. Inspect the existing hosting configuration.
2. Identify the currently used frontend and backend hosting platforms.
3. Deploy the new changes through a supported local-to-preview deployment method, without pushing to GitHub.
4. Prefer an isolated staging or preview deployment rather than overwriting the production website.
5. Configure the preview environment correctly.
6. Do not expose secrets or production credentials.
7. If a hosting provider requires a GitHub push to deploy the modified backend, do not bypass my restriction. Use an alternative supported staging method or clearly report the blocker.
8. Never claim that deployment succeeded unless you have verified the deployed URL.

## 13. Final verification

Before finishing:

- Run the frontend build.
- Run the backend tests.
- Check database migrations.
- Test authentication.
- Test all three aptitude categories.
- Test topic navigation.
- Test question submission.
- Test timers.
- Test mock test results.
- Test progress tracking.
- Test mobile responsiveness.
- Test the AI assistant if configured.
- Check browser console and backend logs.
- Verify that existing CodeCrew features still work.

## 14. Final report

At the end, provide:

1. Features implemented.
2. Files created or modified.
3. Database changes.
4. Tests performed and their results.
5. Any features that remain incomplete.
6. Preview deployment URL.
7. How to access and test Aptitude Arena.
8. Any deployment blockers.

Start by inspecting the existing project and its deployment configuration. Then implement the feature carefully. Do not stop after creating a UI mockup; the features must actually work.

## IMPORTANT: CODECREW SIDEBAR DESIGN AND APTITUDE NAVIGATION

Use the attached screenshot as the exact visual and structural reference for the CodeCrew workspace sidebar.

Add a new **Aptitude** navigation item with the following requirements:

1. Place Aptitude directly below Problems.
2. Place it above Practice IDE.
3. Use a brain icon similar to the screenshot.
4. Use blue text and a subtle dark-blue highlighted background for the active Aptitude page.
5. Display a small NEW badge beside Aptitude.
6. Match the existing sidebar's height, spacing, border radius, typography, icon alignment and overall appearance.
7. Ensure the sidebar remains responsive and works on mobile.
8. Clicking Aptitude must navigate to the new Aptitude Arena dashboard.
9. Preserve all existing sidebar items, navigation routes and functionality.
10. Do not redesign the existing sidebar.

The Aptitude Arena page itself should follow the existing CodeCrew design language while providing its own dashboard, categories, learning modules and practice interface.

The attached screenshot is the reference for the sidebar navigation, not a request to copy the entire Aptitude dashboard page.

# CODECREW – COMPLETE APTITUDE ARENA SYLLABUS

Act as an aptitude curriculum designer and placement preparation expert.

Create and integrate a complete, structured placement aptitude syllabus into the existing CodeCrew Aptitude Arena.

The primary preparation targets are common aptitude, reasoning and verbal assessments used in TCS, Deloitte and other IT companies.

Do not randomly add topics. Use the following syllabus as the foundation.

# SECTION 1: QUANTITATIVE APTITUDE

Organize the following topics into suitable learning modules.

## A. Number System and Basic Mathematics

1. Number Systems
2. Types of Numbers
3. Divisibility Rules
4. HCF and LCM
5. Remainders
6. Unit Digit and Last Digit
7. Simplification and BODMAS
8. Fractions and Decimals
9. Squares, Cubes and Roots

## B. Arithmetic

10. Percentages
11. Ratio and Proportion
12. Averages
13. Problems on Ages
14. Profit and Loss
15. Discount
16. Simple Interest
17. Compound Interest
18. Mixtures and Alligation
19. Partnership

## C. Time and Work

20. Time and Work
21. Work Efficiency
22. Pipes and Cisterns

## D. Speed, Distance and Time

23. Speed, Distance and Time
24. Problems on Trains
25. Boats and Streams
26. Races and Relative Speed

## E. Algebra

27. Linear Equations
28. Quadratic Equations
29. Algebraic Expressions
30. Inequalities

## F. Advanced Mathematics

31. Permutations and Combinations
32. Probability
33. Geometry
34. Mensuration – 2D
35. Mensuration – 3D

## G. Data Interpretation

36. Tables
37. Bar Graphs
38. Line Graphs
39. Pie Charts
40. Mixed Graphs
41. Caselet-Based Data Interpretation

# SECTION 2: LOGICAL REASONING

## A. Basic Reasoning

1. Number Series
2. Alphabet Series
3. Alphanumeric Series
4. Analogies
5. Classification and Odd One Out
6. Coding and Decoding

## B. Analytical Reasoning

7. Blood Relations
8. Direction and Distance
9. Ranking and Order
10. Seating Arrangements – Linear
11. Seating Arrangements – Circular
12. Floor-Based Puzzles
13. Box-Based Puzzles
14. Scheduling Puzzles

## C. Logical Deduction

15. Syllogisms
16. Statement and Conclusion
17. Statement and Assumption
18. Statement and Argument
19. Cause and Effect
20. Logical Deduction
21. Data Sufficiency
22. Venn Diagrams

## D. Critical and Non-Verbal Reasoning

23. Clocks
24. Calendars
25. Mirror Images
26. Water Images
27. Paper Folding and Cutting
28. Embedded Figures
29. Figure Series
30. Pattern Completion
31. Cubes and Dice
32. Input and Output
33. Decision Making
34. Logical Sequence of Words

# SECTION 3: VERBAL ABILITY

## A. Sentence and Paragraph Arrangement

1. Para Jumbles – Arranging Sentences
2. Sentence Rearrangement – Logical Sentence Order
3. Paragraph Completion
4. Sentence Completion

## B. Grammar

5. Parts of Speech
6. Subject-Verb Agreement
7. Tenses – Present, Past and Future
8. Articles – A, An and The
9. Prepositions – In, On, At, By, etc.
10. Pronouns
11. Adjectives
12. Adverbs
13. Conjunctions
14. Modifiers
15. Conditional Sentences
16. Sentence Structure
17. Active and Passive Voice
18. Direct and Indirect Speech
19. Parallelism
20. Punctuation

## C. Vocabulary

21. Synonyms
22. Antonyms
23. One-Word Substitution
24. Idioms and Phrases
25. Phrasal Verbs
26. Commonly Confused Words
27. Contextual Vocabulary
28. Spelling and Word Usage

## D. Reading and Comprehension

29. Reading Comprehension
30. Cloze Test
31. Error Spotting
32. Sentence Correction
33. Sentence Improvement
34. Fill in the Blanks
35. Choosing the Appropriate Word
36. Critical Reasoning
37. Verbal Analogies

# 4. Learning structure for every topic

Every topic must have the following structure:

### A. Concept Learning

- Simple definition.
- Important rules and formulas.
- Step-by-step explanation.
- Important shortcuts.
- Solved examples.
- Common mistakes.
- Placement exam tips.

### B. Practice Questions

Each topic should initially have at least five original practice questions:

- 1 Easy question.
- 2 Medium questions.
- 2 Hard questions.

All questions must be relevant to the topic and have verified answers.

For quantitative questions, verify calculations independently.

For logical reasoning questions, make sure the given information leads to one unambiguous answer.

For verbal questions, check grammar and ensure the correct option is genuinely correct.

Do not use incorrect or randomly generated answers just to fill the question bank.

### C. Explanation

Every question must include:

- Correct answer.
- Detailed explanation.
- Step-by-step solution where necessary.
- Shortcut method where applicable.
- Reason why common incorrect options are wrong, where useful.

### D. Topic Progress

Track:

- Questions attempted.
- Correct answers.
- Incorrect answers.
- Accuracy.
- Completion status.
- Average time per question.
- Difficulty-wise performance.

# 5. Difficulty levels

Use three levels:

**Easy:** Fundamental concepts and direct questions.

**Medium:** Questions requiring multiple steps or application of concepts.

**Hard:** Complex calculations, analytical reasoning and challenging verbal questions.

Students should be able to practise a particular difficulty level independently.

# 6. Learning sequence

Organize topics so students can learn progressively.

Begin with fundamental concepts before moving to advanced topics.

Show prerequisite topics wherever appropriate.

Mark each topic as:

- Core – High-priority placement preparation.
- Intermediate – Important additional practice.
- Advanced – Challenging topics for stronger preparation.

Do not incorrectly describe this priority classification as an official company syllabus.

# 7. Practice modes

Connect the syllabus with these modes:

1. Learn Topic – Understand concepts.
2. Practice Topic – Solve questions.
3. Timed Practice – Solve within a time limit.
4. Sectional Test – Test an entire category.
5. Mixed Practice – Questions from different topics.
6. Full Mock Test – Quantitative, Logical and Verbal combined.
7. Daily Challenge – A small daily practice set.

# 8. Mock test question distribution

Build configurable mock tests with adjustable:

- Number of questions.
- Quantitative, Logical and Verbal distribution.
- Difficulty.
- Time limit.

Provide balanced practice across all three sections.

Include both topic-focused tests and mixed placement-style tests.

Do not hard-code a single exam pattern or claim that every TCS or Deloitte assessment uses the same number of questions or duration.

# 9. Syllabus navigation

The dashboard must display:

Quantitative Aptitude
  → Learning modules
    → Topics
      → Concept
      → Solved examples
      → Practice questions

Logical Reasoning
  → Learning modules
    → Topics
      → Concept
      → Solved examples
      → Practice questions

Verbal Ability
  → Learning modules
    → Topics
      → Concept
      → Solved examples
      → Practice questions

Students must be able to see their learning progress at every level.

# 10. Data and content quality

- Maintain a structured question bank.
- Assign every question to the correct category and topic.
- Store explanations with questions.
- Support future question additions.
- Avoid duplicate questions.
- Use original questions, not copied proprietary exam material.
- Ensure all answer keys are verified.
- Make the question bank easy to maintain.
- Do not hard-code the syllabus separately in multiple frontend components.

# 11. Final requirements

After integrating the syllabus:

1. Verify all three sections are visible.
2. Verify every topic can be opened.
3. Verify concept pages display correctly.
4. Verify practice questions work.
5. Verify question explanations.
6. Verify difficulty filters.
7. Verify progress tracking.
8. Verify sectional tests.
9. Verify mixed mock tests.
10. Verify mobile responsiveness.

The final result should be a complete placement aptitude learning system, not simply a static syllabus page.

Keep the syllabus expandable so new topics, questions and company-specific practice sets can be added later.