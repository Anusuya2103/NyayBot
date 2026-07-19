# Implementation Plan

- [ ] 1. Write bug condition exploration test
  - **Property 1: Bug Condition** - Missing Pages, Hardcoded Navbar, Vite CSS
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bugs exist
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate each bug exists
  - **Scoped PBT Approach**: For the missing-route bugs, scope to concrete failing paths (`/history`, `/voice`). For the Navbar bug, seed `useAuthStore` with `{ full_name: 'Priya Sharma', email: 'priya@test.com' }` and assert those strings appear. For the CSS bug, assert `.counter` is absent from `App.css` content.
  - Test 1 (Bug Condition A): Import `History` from `./pages/History` — assert it is a valid React component (export exists), assert rendering it produces non-empty output. Run on UNFIXED code — **EXPECTED FAILURE**: empty file has no export.
  - Test 2 (Bug Condition B): Import `Voice` from `./pages/Voice` — same assertions as above. Run on UNFIXED code — **EXPECTED FAILURE**.
  - Test 3 (Bug Condition C): Render `Navbar` with `isAuthenticated=true` while `useAuthStore` is seeded with `{ full_name: 'Priya Sharma', email: 'priya@test.com' }` — assert the rendered output does NOT contain the literal string `"User"` in the profile dropdown name slot and does NOT contain `"user@example.com"`. Run on UNFIXED code — **EXPECTED FAILURE**: hardcoded strings are present.
  - Test 4 (Bug Condition D): Read `App.css` file content as a string — assert it does NOT contain `.counter` and does NOT contain `.hero`. Run on UNFIXED code — **EXPECTED FAILURE**: boilerplate classes are present.
  - Test 5 (Bug Condition E — router): Render `App` with `MemoryRouter` pointing to `/history` with a mocked authenticated state — assert the current URL is still `/history` (not `/`). Run on UNFIXED code — **EXPECTED FAILURE**: wildcard redirect fires.
  - Document counterexamples found (e.g., "History module has no export", "Navbar shows 'User' regardless of auth store", ".counter found in App.css", "/history redirects to /")
  - Mark task complete when tests are written, run, and each failure is documented
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

- [ ] 2. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - Existing Routes, Auth Guards, Unauthenticated Navbar, Sidebar
  - **IMPORTANT**: Follow observation-first methodology — run on UNFIXED code, observe passing output, encode as tests
  - Observe: rendering `<App>` at `/` renders the Home page (not blank, not redirected)
  - Observe: rendering `<App>` at `/chat` with authenticated state renders the Chat page
  - Observe: rendering `<App>` at `/authorities` with authenticated state renders the Authorities page
  - Observe: rendering `<App>` at `/login` renders the Login page
  - Observe: rendering `<Navbar isAuthenticated={false} onLogout={...}>` renders "Sign In" and "Get Started Free", NO profile dropdown visible
  - Observe: rendering `<App>` at `/history` with UNAUTHENTICATED state redirects to `/login`
  - Observe: calling `useAuthStore().logout()` clears `access_token` and `refresh_token` from localStorage and sets `isAuthenticated` to false
  - Write property-based test: for any random authenticated `user` object with `full_name` and `email` fields, the Navbar renders those exact values in the dropdown (not "User" / "user@example.com") — **this property SHOULD FAIL on unfixed code** (expected: confirms bug), and PASS after fix
  - Write property-based test: for any array of 0–50 chat sessions returned by a mocked `chatApi.getHistory`, the History page renders without throwing and shows exactly that many session cards — run on FIXED code
  - Write property-based test: for any authenticated/unauthenticated boolean, `ProtectedRoute` allows access when `true` and redirects to `/login` when `false`
  - Verify all preservation tests (except the Navbar PBT above) PASS on UNFIXED code
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_

- [ ] 3. Fix for missing History/Voice pages, missing routes, hardcoded Navbar user data, and Vite scaffold CSS

  - [ ] 3.1 Implement `History.tsx`
    - Create `frontend/src/pages/History.tsx` with a named export `History`
    - On mount, call `chatApi.getHistory()` via `useEffect`; hold `sessions`, `isLoading`, and `error` in local state
    - While loading, render 3 skeleton cards (`animate-pulse`, `bg-gray-100`, `rounded-2xl`, `h-20`) to match the design system loading pattern used elsewhere
    - When sessions is empty (and not loading/error), render a polished empty state: centered `MessageSquare` icon from lucide-react, heading "No chat history yet", subtext, and a `<Link to="/chat">` CTA button styled with `btn-primary`
    - When sessions is non-empty, render a `space-y-4` list; each session card is a `bg-white rounded-2xl border border-gray-100 shadow-soft p-5` div showing: truncated first-message title (max 60 chars), formatted date via `toLocaleDateString`, a "Resume" button (`navigate('/chat', { state: { sessionId } })`), and a "Delete" button (calls `chatApi.deleteSession(id)` then refetches, with a loading/disabled state during deletion)
    - On API error, render a friendly error card with a "Try Again" button that re-triggers the fetch
    - Wrap the page in `<div className="max-w-4xl mx-auto space-y-6">` with a page header `<h1>` ("Chat History") styled with `text-3xl font-bold text-legal-dark font-serif` to match the existing pattern
    - _Bug_Condition: isBugCondition where input.component == 'History' AND componentHasImplementation == false_
    - _Expected_Behavior: polished History page renders session list, empty state, loading skeleton, delete/resume actions_
    - _Preservation: does not modify any other page or component_
    - _Requirements: 2.1, 3.1_

  - [ ] 3.2 Implement `Voice.tsx`
    - Create `frontend/src/pages/Voice.tsx` with a named export `Voice`
    - Import and render `VoiceInput` from `../../components/voice/VoiceInput` (the component is already fully implemented)
    - Wrap in `<div className="py-4">` to provide standard page padding consistent with other pages
    - _Bug_Condition: isBugCondition where input.component == 'Voice' AND componentHasImplementation == false_
    - _Expected_Behavior: Voice page renders the existing VoiceInput component with full microphone UI_
    - _Preservation: does not modify VoiceInput or any other component_
    - _Requirements: 2.2, 3.1_

  - [ ] 3.3 Add `/history` and `/voice` routes in `App.tsx`
    - Add `import { History } from './pages/History'` and `import { Voice } from './pages/Voice'` at the top of `frontend/src/App.tsx`
    - Inside the `<Route path="/" element={<Layout />}>` block, add two new routes after the `authorities` route:
      ```
      <Route path="history" element={<ProtectedRoute><PageTransition><History /></PageTransition></ProtectedRoute>} />
      <Route path="voice" element={<ProtectedRoute><PageTransition><Voice /></PageTransition></ProtectedRoute>} />
      ```
    - Both routes must be wrapped in the existing `ProtectedRoute` and `PageTransition` HOCs exactly as `chat` and `authorities` are
    - No other changes to `App.tsx`
    - _Bug_Condition: isBugCondition where input.action == NAVIGATE AND input.path IN ['/history', '/voice'] AND routeDefinedFor(path) == false_
    - _Expected_Behavior: navigating to /history or /voice renders the correct page; unauthenticated users redirect to /login_
    - _Preservation: all existing routes (/,  /chat, /authorities, /login, /register, wildcard) are unchanged_
    - _Requirements: 2.3, 3.2_

  - [ ] 3.4 Wire Navbar profile dropdown to `useAuthStore`
    - In `frontend/src/components/layout/Navbar.tsx`, add `import { useAuthStore } from '../../store/authStore'` at the top
    - Inside the component body (after the existing `useState` and `useLocation` calls), add `const { user } = useAuthStore()`
    - Replace `<p className="text-sm font-medium text-legal-dark">User</p>` with `<p className="text-sm font-medium text-legal-dark">{user?.full_name || 'User'}</p>`
    - Replace `<p className="text-xs text-gray-500">user@example.com</p>` with `<p className="text-xs text-gray-500">{user?.email || ''}</p>`
    - Replace the hardcoded avatar letter `U` with `{(user?.full_name?.[0] || 'U').toUpperCase()}`
    - No other changes to `Navbar.tsx` — do not touch any other section of the file
    - _Bug_Condition: isBugCondition where input.action == OPEN_PROFILE_DROPDOWN AND isAuthenticated == true AND navbarReadsFromAuthStore == false_
    - _Expected_Behavior: dropdown displays user.full_name and user.email from the auth store_
    - _Preservation: unauthenticated Navbar (Sign In / Get Started Free buttons) is completely unaffected; mobile menu is unaffected_
    - _Requirements: 2.4, 3.4_

  - [ ] 3.5 Clean `App.css` of Vite scaffold boilerplate
    - Open `frontend/src/App.css` and delete all content — the entire file consists of Vite boilerplate (`.counter`, `.hero`, `#center`, `#next-steps`, `#docs`, `#spacer`, `.ticks` and all their rules)
    - Leave the file empty (do not delete the file itself or remove its import, to avoid breaking any future additions)
    - All real application styles live in `index.css` via Tailwind directives; this file has no NyayBot-specific rules to preserve
    - _Bug_Condition: isBugCondition where input.action == LOAD_STYLESHEET AND containsViteBoilerplate(App.css) == true_
    - _Expected_Behavior: App.css contains no .counter, .hero, #center, #next-steps, #docs, #spacer, or .ticks selectors_
    - _Preservation: index.css and all Tailwind styles are untouched_
    - _Requirements: 2.5_

  - [ ] 3.6 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - Missing Pages, Hardcoded Navbar, Vite CSS
    - **IMPORTANT**: Re-run the SAME tests from task 1 — do NOT write new tests
    - The tests from task 1 encode the expected behavior; when they pass, the bugs are confirmed fixed
    - Run all five exploration tests from step 1 against the fixed codebase
    - **EXPECTED OUTCOME**: All five tests PASS (confirms all five bugs are fixed)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

  - [ ] 3.7 Verify preservation tests still pass
    - **Property 2: Preservation** - Existing Routes, Auth Guards, Unauthenticated Navbar, Sidebar
    - **IMPORTANT**: Re-run the SAME tests from task 2 — do NOT write new tests
    - Run all preservation property tests from step 2 against the fixed codebase
    - **EXPECTED OUTCOME**: All preservation tests PASS (confirms no regressions)
    - Confirm existing pages (`/`, `/chat`, `/authorities`, `/login`, `/register`) render identically
    - Confirm unauthenticated Navbar still shows "Sign In" / "Get Started Free" and no profile dropdown
    - Confirm `ProtectedRoute` still redirects unauthenticated users away from `/history` and `/voice`
    - Confirm logout still clears tokens and sets `isAuthenticated` to false

- [ ] 4. Checkpoint - Ensure all tests pass
  - Run the full test suite and confirm zero failures
  - Ensure Property 1 (bug condition) tests all pass — confirming all five fixes are live
  - Ensure Property 2 (preservation) tests all pass — confirming no regressions
  - Verify the app builds without TypeScript or lint errors (`tsc --noEmit`)
  - Ask the user if any questions arise before marking complete
