# Frontend UI Polish Bugfix Design

## Overview

The NyayBot frontend has five gaps that make the app look unfinished: two empty page components (`History.tsx`, `Voice.tsx`), two missing routes in `App.tsx`, a Navbar profile dropdown that displays hardcoded placeholder text instead of real auth state, and a leftover Vite scaffold `App.css` that was never cleaned up.

The fix is minimal and surgical — implement the two missing pages to match the existing design system, register their routes as protected, wire the Navbar dropdown to `useAuthStore`, and purge `App.css` of all Vite boilerplate. No existing pages, routes, or components are modified beyond the five targeted files.

## Glossary

- **Bug_Condition (C)**: The set of conditions that expose the defect — either navigating to a missing route, viewing the Navbar dropdown while authenticated, or loading the unmodified `App.css`
- **Property (P)**: The desired correct behavior for each bug condition — correct page render, real user data, or a clean stylesheet
- **Preservation**: All currently working pages (`/`, `/chat`, `/authorities`, `/login`, `/register`), auth guards, logout flow, sidebar, and unauthenticated Navbar must be completely unaffected
- **`History.tsx`**: The page component at `frontend/src/pages/History.tsx` — currently empty, will render the user's past chat sessions
- **`Voice.tsx`**: The page component at `frontend/src/pages/Voice.tsx` — currently empty, will wrap the existing `VoiceInput` component
- **`App.tsx`**: The root router at `frontend/src/App.tsx` — currently missing `/history` and `/voice` route definitions
- **`Navbar.tsx`**: The navigation bar at `frontend/src/components/layout/Navbar.tsx` — currently renders hardcoded "User" / "user@example.com" in the profile dropdown
- **`App.css`**: The global stylesheet at `frontend/src/App.css` — currently contains Vite scaffold boilerplate classes never used by NyayBot
- **`useAuthStore`**: The Zustand auth store at `frontend/src/store/authStore.ts` — exposes `user` (with `full_name` and `email`), `isAuthenticated`, and `logout`
- **`chatApi`**: The API client in `frontend/src/api/client.ts` — exposes `getHistory`, `getSession`, and `deleteSession` for the History page
- **`ProtectedRoute`**: The HOC in `App.tsx` that redirects unauthenticated users to `/login`

## Bug Details

### Bug Condition

The bug manifests across five distinct conditions within the same frontend codebase. Each maps to a specific user action that triggers defective or missing behavior.

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input — a user action or page load event
  OUTPUT: boolean

  RETURN (
    (input.action == NAVIGATE AND input.path IN ['/history', '/voice']
      AND routeDefinedFor(input.path) == false)
    OR
    (input.action == RENDER_COMPONENT AND input.component IN ['History', 'Voice']
      AND componentHasImplementation(input.component) == false)
    OR
    (input.action == OPEN_PROFILE_DROPDOWN
      AND isAuthenticated == true
      AND navbarReadsFromAuthStore == false)
    OR
    (input.action == LOAD_STYLESHEET AND stylesheet == 'App.css'
      AND containsViteBoilerplate(stylesheet) == true)
  )
END FUNCTION
```

### Examples

- Navigate to `/history` → blank white screen (History.tsx is empty, route falls to wildcard redirect)
- Navigate to `/voice` → blank white screen (Voice.tsx is empty, route falls to wildcard redirect)
- Click "History" in sidebar → redirected to `/` home page instead of `/history`
- Click "Voice Input" in sidebar → redirected to `/` home page instead of `/voice`
- Open Navbar profile dropdown while logged in as "Priya Sharma / priya@example.com" → sees "User" and "user@example.com"
- Inspect the page stylesheet → `.counter`, `.hero`, `#center`, `#next-steps` Vite classes are present

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- `/`, `/chat`, `/authorities`, `/login`, `/register` pages must render exactly as before
- `ProtectedRoute` must continue redirecting unauthenticated users to `/login` for `/chat`, `/authorities`, `/history`, and `/voice`
- Logout must continue clearing tokens and redirecting to `/login`
- The Navbar for unauthenticated users must continue showing "Sign In" and "Get Started Free" — no profile dropdown
- The Sidebar must continue being visible only for authenticated users and highlighting the active route
- No changes to `Navbar.tsx` outside the two hardcoded strings in the profile dropdown section

**Scope:**
All inputs that do NOT involve the five targeted files (History.tsx, Voice.tsx, App.tsx route additions, Navbar dropdown text, App.css content) must be completely unaffected by this fix.

## Hypothesized Root Cause

1. **Empty page stubs**: `History.tsx` and `Voice.tsx` were created as empty files during project scaffolding and never implemented. No component body, no exports, nothing to render.

2. **Missing route registrations**: When `History.tsx` and `Voice.tsx` were scaffolded, the corresponding `<Route>` entries were never added to `App.tsx`. The wildcard `<Route path="*" element={<Navigate to="/" replace />} />` catches all unknown paths, so both URLs silently redirect to home.

3. **Hardcoded Navbar placeholder**: The `Navbar.tsx` profile dropdown was written with placeholder strings during initial development. The `useAuthStore` import is not present in `Navbar.tsx` at all — the component receives only `isAuthenticated` and `onLogout` as props, so there is no path for real user data to reach the dropdown without adding the store hook.

4. **Stale `App.css`**: The project was initialized with `npm create vite` which generates a boilerplate `App.css`. The developer cleaned up `App.tsx` and `main.tsx` but left `App.css` untouched. The file is imported via `main.tsx` (or `App.tsx`), so its classes are globally available even though none are used.

## Correctness Properties

Property 1: Bug Condition — Missing Pages Render Correctly

_For any_ navigation to `/history` or `/voice` by an authenticated user, the fixed application SHALL render the corresponding polished page component (History or Voice) with visible UI elements matching the NyayBot design system, and SHALL NOT redirect the user away from the requested path.

**Validates: Requirements 2.1, 2.2, 2.3**

Property 2: Bug Condition — Navbar Displays Real User Data

_For any_ authenticated user who opens the Navbar profile dropdown, the fixed Navbar SHALL display the user's actual `full_name` and `email` sourced from `useAuthStore().user`, and SHALL NOT display the literal strings "User" or "user@example.com".

**Validates: Requirements 2.4**

Property 3: Bug Condition — App.css Contains No Vite Boilerplate

_For any_ load of the application stylesheet, the fixed `App.css` SHALL NOT contain any of the Vite scaffold class selectors (`.counter`, `.hero`, `#center`, `#next-steps`, `#docs`, `#spacer`, `.ticks`) and SHALL contain only styles relevant to NyayBot or be empty.

**Validates: Requirements 2.5**

Property 4: Preservation — Existing Routes and Pages Unaffected

_For any_ navigation to `/`, `/chat`, `/authorities`, `/login`, or `/register`, the fixed application SHALL produce exactly the same rendered output as the original application, preserving all existing page designs, component behavior, and route guards.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5**

## Fix Implementation

### Changes Required

Assuming our root cause analysis is correct:

**File 1**: `frontend/src/pages/History.tsx`

**Specific Changes**:
1. **Implement History page component**: Full polished page matching the existing design system (white cards, `shadow-soft`, `rounded-2xl`, `primary-*` color palette, Framer Motion animations, Inter/Playfair fonts)
2. **Fetch sessions on mount**: Call `chatApi.getHistory()` inside a `useEffect`, display a loading skeleton while fetching
3. **Session list**: Each session card shows a generated title (first message content, truncated), formatted date, and two actions — "Resume" (navigates to `/chat` with `sessionId`) and "Delete" (calls `chatApi.deleteSession` then refetches)
4. **Empty state**: Display a polished empty state when there are no sessions, with a CTA to `/chat`
5. **Error state**: Display a friendly error message if the API call fails

**File 2**: `frontend/src/pages/Voice.tsx`

**Specific Changes**:
1. **Implement Voice page component**: Re-export or render the existing `VoiceInput` component from `frontend/src/components/voice/VoiceInput.tsx`, which is already fully implemented
2. **Page wrapper**: Wrap in the standard page layout div (`space-y-8`, `max-w-2xl mx-auto`) that matches the existing `VoiceInput` component's own structure — or simply re-export it directly as the page

**File 3**: `frontend/src/App.tsx`

**Specific Changes**:
1. **Import History and Voice**: Add `import { History } from './pages/History'` and `import { Voice } from './pages/Voice'`
2. **Add `/history` route**: Inside the `<Route path="/" element={<Layout />}>` block, add a `ProtectedRoute`-wrapped route for `path="history"` rendering `<History />`
3. **Add `/voice` route**: Same pattern for `path="voice"` rendering `<Voice />`

**File 4**: `frontend/src/components/layout/Navbar.tsx`

**Specific Changes**:
1. **Import `useAuthStore`**: Add `import { useAuthStore } from '../../store/authStore'` at the top of the file
2. **Read user data**: Inside the component body, destructure `const { user } = useAuthStore()`
3. **Replace hardcoded strings**: Change `<p className="...">User</p>` to `<p className="...">{user?.full_name || 'User'}</p>` and `<p className="...">user@example.com</p>` to `<p className="...">{user?.email || ''}</p>`
4. **Update avatar initial**: Change the hardcoded `U` avatar letter to `{(user?.full_name?.[0] || 'U').toUpperCase()}`

**File 5**: `frontend/src/App.css`

**Specific Changes**:
1. **Remove all Vite boilerplate**: Delete the entire file content (`.counter`, `.hero`, `#center`, `#next-steps`, `#docs`, `#spacer`, `.ticks` and all their rules)
2. **Leave empty or omit**: The file can be left empty (or the import removed from `main.tsx`) since all real styles live in `index.css`

## Testing Strategy

### Validation Approach

The testing strategy follows a two-phase approach: first, confirm the bugs exist on unfixed code (exploratory), then verify the fixes work and that nothing regressed (fix + preservation checking).

### Exploratory Bug Condition Checking

**Goal**: Surface counterexamples that demonstrate each bug on UNFIXED code. Confirm root cause analysis.

**Test Plan**: Navigate to each buggy route, inspect the Navbar dropdown with a test user loaded, and scan `App.css` for Vite selectors. Run against the unmodified codebase to observe failures.

**Test Cases**:
1. **Missing route test**: Navigate to `/history` and `/voice` as authenticated user — assert current URL is `/` (confirming wildcard redirect) (will fail fix check on unfixed code)
2. **Empty component test**: Import `History` and `Voice`, render them, assert output is not empty (will fail on unfixed code — empty file has no export)
3. **Navbar user data test**: Render `Navbar` with `isAuthenticated=true` and `useAuthStore` seeded with `{full_name: 'Priya Sharma', email: 'priya@test.com'}` — assert "User" and "user@example.com" are NOT in the output (will fail on unfixed code)
4. **App.css boilerplate test**: Read `App.css` content and assert it does not contain `.counter` or `.hero` (will fail on unfixed code)

**Expected Counterexamples**:
- Routes `/history` and `/voice` redirect to `/` instead of rendering pages
- `History` and `Voice` modules fail to export a React component (empty files)
- Navbar dropdown contains literal "User" and "user@example.com" regardless of auth state
- `App.css` contains `.counter`, `.hero`, and other Vite-specific selectors

### Fix Checking

**Goal**: Verify that for all inputs where the bug condition holds, the fixed code produces correct behavior.

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition(input) DO
  result := fixedCode(input)
  ASSERT expectedBehavior(result)
END FOR
```

Concretely:
- Navigate to `/history` as authenticated user → assert History page component is rendered, URL stays `/history`
- Navigate to `/voice` as authenticated user → assert Voice page component is rendered, URL stays `/voice`
- Open Navbar dropdown with `user = { full_name: 'Priya Sharma', email: 'priya@test.com' }` → assert "Priya Sharma" and "priya@test.com" appear
- Read fixed `App.css` → assert none of `.counter`, `.hero`, `#center`, `#next-steps` exist in the file

### Preservation Checking

**Goal**: Verify that for all inputs where the bug condition does NOT hold, the fixed code behaves identically to the original.

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition(input) DO
  ASSERT originalCode(input) = fixedCode(input)
END FOR
```

**Testing Approach**: Snapshot and behavioral tests for existing pages ensure no regressions from the five targeted file changes. Property-based testing is appropriate for verifying the Navbar renders correctly across a wide range of `user` shapes (null, partial, full).

**Test Cases**:
1. **Existing pages preservation**: Render `/`, `/chat`, `/authorities` and assert they match their pre-fix snapshots
2. **Unauthenticated Navbar preservation**: Render `Navbar` with `isAuthenticated=false` — assert "Sign In" and "Get Started Free" are present, no profile dropdown
3. **Auth guard preservation**: Navigate to `/history` and `/voice` as unauthenticated user → assert redirect to `/login`
4. **Logout preservation**: Call `logout()` from auth store → assert tokens cleared and redirect to `/login`
5. **Sidebar preservation**: Render `Sidebar` with `isAuthenticated=true` → assert all five nav items are present with correct paths

### Unit Tests

- Test `History.tsx` renders session list from `chatApi.getHistory` mock
- Test `History.tsx` renders empty state when API returns no sessions
- Test `History.tsx` calls `chatApi.deleteSession` and refetches on delete action
- Test `Voice.tsx` renders `VoiceInput` component
- Test `Navbar.tsx` displays `user.full_name` and `user.email` from store when authenticated
- Test `Navbar.tsx` falls back to "User" when `user` is null (not yet loaded)

### Property-Based Tests

- Generate random `user` objects with arbitrary `full_name` and `email` strings — verify Navbar always displays those values and never the literal "User" / "user@example.com" when user is non-null
- Generate random arrays of chat sessions (0–50 items) — verify History page always renders without crashing and shows exactly N session cards
- Generate random authenticated/unauthenticated states — verify route guards always redirect unauthenticated users away from `/history` and `/voice`

### Integration Tests

- Full flow: login → navigate to `/history` via sidebar → verify page loads and sessions are displayed
- Full flow: login → navigate to `/voice` via sidebar → verify microphone UI is visible
- Full flow: login → open Navbar profile dropdown → verify real user name and email shown → click logout → verify redirect to `/login`
- Full flow: unauthenticated → attempt to navigate to `/history` → verify redirect to `/login`
