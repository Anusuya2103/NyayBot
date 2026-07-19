# Bugfix Requirements Document

## Introduction

The NyayBot frontend (React + TypeScript + Tailwind + Vite) has several incomplete areas that make it look unfinished and unprofessional. Specifically, the History and Voice pages are empty files that render blank screens, their routes are missing from the router, the Navbar shows hardcoded placeholder user data instead of real auth state, and the default Vite scaffold CSS (`App.css`) has never been cleaned up. These gaps create broken navigation flows and placeholder-looking UI that undermines the otherwise polished design system already in place.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN a user navigates to `/history` THEN the system renders a blank white page because `History.tsx` has no implementation

1.2 WHEN a user navigates to `/voice` THEN the system renders a blank white page because `Voice.tsx` has no implementation

1.3 WHEN a user clicks the "History" or "Voice Input" sidebar links THEN the system redirects to `/` (home) because neither route exists in `App.tsx`, falling through to the wildcard `Navigate` redirect

1.4 WHEN an authenticated user opens the Navbar profile dropdown THEN the system displays hardcoded "User" and "user@example.com" text instead of the actual user's name and email from the auth store

1.5 WHEN `App.css` is loaded THEN the system includes unused Vite scaffold CSS (`.counter`, `.hero`, `#center`, `#next-steps`, etc.) that was never removed after project initialization

### Expected Behavior (Correct)

2.1 WHEN a user navigates to `/history` THEN the system SHALL render a polished, complete History page showing the user's past chat sessions with session titles, dates, and the ability to resume or delete sessions

2.2 WHEN a user navigates to `/voice` THEN the system SHALL render a polished, complete Voice Input page with a microphone UI, recording state feedback, transcript display, and submission to the chat flow

2.3 WHEN a user clicks the "History" or "Voice Input" sidebar links THEN the system SHALL route correctly to `/history` and `/voice` respectively, rendering the appropriate protected page

2.4 WHEN an authenticated user opens the Navbar profile dropdown THEN the system SHALL display the actual user's `full_name` and `email` sourced from `useAuthStore`

2.5 WHEN `App.css` is loaded THEN the system SHALL contain only styles relevant to NyayBot (or be empty/removed) with no leftover Vite boilerplate

### Unchanged Behavior (Regression Prevention)

3.1 WHEN a user navigates to `/`, `/chat`, `/authorities`, `/login`, or `/register` THEN the system SHALL CONTINUE TO render those pages correctly with their existing polished designs

3.2 WHEN an unauthenticated user tries to access `/history` or `/voice` THEN the system SHALL CONTINUE TO redirect them to `/login` via the existing `ProtectedRoute` guard

3.3 WHEN a user logs out THEN the system SHALL CONTINUE TO clear auth state, remove tokens, and redirect to `/login`

3.4 WHEN the Navbar renders for an unauthenticated user THEN the system SHALL CONTINUE TO show the "Sign In" and "Get Started Free" buttons without a profile dropdown

3.5 WHEN the sidebar renders THEN the system SHALL CONTINUE TO only be visible for authenticated users and highlight the currently active route
