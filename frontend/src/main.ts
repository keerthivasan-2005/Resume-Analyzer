import './style.css'

// ===== CONSTANTS =====
// Use VITE_API_URL env var when set (production), otherwise fall back to localhost for dev.
const API_BASE: string = (import.meta as any).env?.VITE_API_URL ?? 'http://localhost:8000'

// ===== STATE =====
interface User {
  id: number
  name: string
  email: string
  target_role?: string
  created_at: string
}

interface JobRole {
  id: number
  title: string
  category: string
  description?: string
  required_skills: string[]
  optional_skills: string[]
  min_experience?: string
}

interface RecommendationItem {
  skill: string
  priority: string
  reason: string
  recommended_topics: string[]
}

interface AnalysisResult {
  id: number
  user_id: number
  job_role_id?: number
  filename: string
  file_size: number
  target_role: string
  matched_skills: string[]
  missing_skills: string[]
  optional_matched_skills: string[]
  all_extracted_skills: string[]
  match_percentage: number
  rating: string
  recommendations: RecommendationItem[]
  message?: string
  created_at: string
  // Mode-aware fields (populated by backend for both modes)
  analysis_mode?: string              // "job_role" | "custom_jd"
  jd_company?: string
  jd_required_skills?: string[]
  jd_preferred_skills?: string[]
  matched_required?: string[]
  missing_required?: string[]
  required_match_percentage?: number  // primary score for custom_jd
}

interface CustomJDResult {
  id: number
  user_id: number
  filename: string
  file_size: number
  analysis_mode: string
  job_title: string
  company_name?: string
  jd_required_skills: string[]
  jd_preferred_skills: string[]
  jd_all_skills: string[]
  resume_skills: string[]
  matched_required: string[]
  missing_required: string[]
  matched_preferred: string[]
  missing_preferred: string[]
  required_match_percentage: number
  preferred_match_percentage?: number
  rating: string
  experience_requirements: string[]
  recommendations: RecommendationItem[]
  message?: string
  created_at: string
}

let currentUser: User | null = null
let currentToken: string | null = localStorage.getItem('sb_token')
let currentResult: AnalysisResult | null = null
let currentJDResult: CustomJDResult | null = null
let jobRoles: JobRole[] = []
let selectedFile: File | null = null
let analyzeMode: 'job_role' | 'custom_jd' = 'job_role'

// ===== API HELPERS =====
async function apiFetch(path: string, options: RequestInit = {}) {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {})
  }
  if (currentToken) headers['Authorization'] = `Bearer ${currentToken}`
  if (options.body instanceof FormData) delete headers['Content-Type']

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Network error' }))
    throw new Error(err.detail || `HTTP ${res.status}`)
  }
  return res.json()
}

// ===== AUTH =====
async function register(name: string, email: string, password: string, targetRole?: string) {
  const data = await apiFetch('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify({ name, email, password, target_role: targetRole || null })
  })
  currentToken = data.access_token
  currentUser = data.user
  localStorage.setItem('sb_token', currentToken!)
}

async function login(email: string, password: string) {
  const data = await apiFetch('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password })
  })
  currentToken = data.access_token
  currentUser = data.user
  localStorage.setItem('sb_token', currentToken!)
}

async function fetchMe() {
  try {
    currentUser = await apiFetch('/api/auth/me')
    return true
  } catch {
    currentToken = null
    currentUser = null
    localStorage.removeItem('sb_token')
    return false
  }
}

function logout() {
  currentToken = null
  currentUser = null
  localStorage.removeItem('sb_token')
  showPage('landing')
}

// ===== JOB ROLES =====
async function fetchJobRoles() {
  if (jobRoles.length > 0) return jobRoles
  jobRoles = await apiFetch('/api/job-roles')
  return jobRoles
}

// ===== ANALYSIS =====
async function analyzeResume(file: File, jobRoleId: number): Promise<AnalysisResult> {
  const form = new FormData()
  form.append('file', file)
  form.append('job_role_id', String(jobRoleId))
  return apiFetch('/api/resume/analyze', { method: 'POST', body: form, headers: {} })
}

async function analyzeJD(file: File, jdText: string, jobTitle: string, companyName: string): Promise<CustomJDResult> {
  const form = new FormData()
  form.append('file', file)
  form.append('jd_text', jdText)
  if (jobTitle) form.append('job_title', jobTitle)
  if (companyName) form.append('company_name', companyName)
  return apiFetch('/api/resume/analyze-jd', { method: 'POST', body: form, headers: {} })
}

async function fetchHistory(): Promise<AnalysisResult[]> {
  return apiFetch('/api/analysis/history')
}

async function fetchAnalysis(id: number): Promise<AnalysisResult> {
  return apiFetch(`/api/analysis/${id}`)
}

// ===== TOAST =====
function showToast(msg: string, type: 'success' | 'error' | 'info' = 'info') {
  const icons: Record<string, string> = { success: '✅', error: '❌', info: 'ℹ️' }
  const container = document.getElementById('toast-container')!
  const toast = document.createElement('div')
  toast.className = `toast ${type}`
  toast.innerHTML = `<span>${icons[type]}</span><span>${escHtml(msg)}</span>`
  container.appendChild(toast)
  setTimeout(() => { toast.style.opacity = '0'; toast.style.transition = 'opacity 0.3s'; setTimeout(() => toast.remove(), 300) }, 3500)
}

// ===== UTILS =====
function escHtml(s: string) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function formatFileSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`
}

function getRatingClass(rating: string) {
  // Maps backend rating strings to CSS class names.
  // Backend values: "Excellent Match" | "Good Match" | "Moderate Skill Gap" | "Significant Skill Gap"
  const r = rating.toLowerCase()
  if (r.includes('excellent')) return 'excellent'
  if (r.includes('good')) return 'good'
  if (r.includes('moderate')) return 'average'
  return 'poor'  // "significant skill gap" or any unknown value
}

function getScoreClass(pct: number) {
  // Thresholds aligned with backend calculate_rating():
  //   >= 80 -> Excellent Match  >= 60 -> Good Match  >= 40 -> Moderate  < 40 -> Significant
  if (pct >= 80) return 'score-excellent'
  if (pct >= 60) return 'score-good'
  if (pct >= 40) return 'score-average'
  return 'score-poor'
}

function getUserInitials(name: string) {
  return name.split(' ').map(n => n[0]).join('').slice(0, 2).toUpperCase()
}

// ===== PAGE ROUTER =====
type Page = 'landing' | 'login' | 'register' | 'dashboard' | 'analyze' | 'result' | 'jd-result' | 'history'

function showPage(page: Page) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'))
  const el = document.getElementById(`page-${page}`)
  if (el) el.classList.add('active')

  // Update nav
  const navEl = document.getElementById('main-navbar')
  const authPages = ['landing', 'login', 'register']
  if (navEl) navEl.style.display = authPages.includes(page) ? 'none' : 'flex'

  // Update active nav link
  document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'))
  const navTarget = page === 'jd-result' ? 'analyze' : page
  const activeLink = document.querySelector(`[data-nav="${navTarget}"]`)
  if (activeLink) activeLink.classList.add('active')

  // Trigger page-specific init
  if (page === 'dashboard') initDashboard()
  if (page === 'analyze') initAnalyzePage()
  if (page === 'history') initHistoryPage()
}

// ===== APP SHELL =====
function render() {
  const app = document.getElementById('app')!
  app.innerHTML = `
    <!-- TOAST -->
    <div id="toast-container" class="toast-container"></div>

    <!-- LOADING OVERLAY -->
    <div id="loading-overlay" class="loading-overlay" style="display:none">
      <div class="loading-spinner"></div>
      <p class="loading-text" id="loading-text">Analyzing your resume...</p>
    </div>

    <!-- NAVBAR -->
    <nav class="navbar" id="main-navbar" style="display:none">
      <div class="navbar-brand" onclick="window.sbNav('dashboard')">
        <div class="navbar-logo">SB</div>
        <span class="navbar-title">SkillBridge</span>
      </div>
      <div class="navbar-nav">
        <button class="nav-link" data-nav="dashboard" onclick="window.sbNav('dashboard')">📊 Dashboard</button>
        <button class="nav-link" data-nav="analyze" onclick="window.sbNav('analyze')">🔬 Analyze Resume</button>
        <button class="nav-link" data-nav="history" onclick="window.sbNav('history')">📋 History</button>
      </div>
      <div class="navbar-user">
        <div class="user-badge" id="user-badge">
          <div class="user-avatar" id="user-avatar">?</div>
          <span class="user-name" id="user-name-display">User</span>
        </div>
        <button class="btn-logout" onclick="window.sbLogout()">Sign Out</button>
      </div>
    </nav>

    <!-- LANDING PAGE -->
    <div id="page-landing" class="page">
      <div class="hero-section">
        <div class="hero-glow"></div>
        <span class="hero-badge">✨ AI-Powered Career Intelligence</span>
        <h1 class="hero-title">
          Bridge the Gap Between<br>
          <span class="gradient">Your Skills & Your Dream Job</span>
        </h1>
        <p class="hero-description">
          Upload your resume, choose your target role, and get a detailed AI-powered
          skill gap analysis with personalized learning recommendations.
        </p>
        <div class="hero-actions">
          <button class="btn btn-primary" onclick="window.sbNav('register')" style="font-size:1rem;padding:0.875rem 2rem">
            🚀 Get Started Free
          </button>
          <button class="btn btn-secondary" onclick="window.sbNav('login')" style="font-size:1rem;padding:0.875rem 2rem">
            Sign In
          </button>
        </div>
        <div class="hero-features">
          <div class="hero-feature"><div class="hero-feature-dot"></div>PDF Resume Upload</div>
          <div class="hero-feature"><div class="hero-feature-dot"></div>7 Job Role Profiles</div>
          <div class="hero-feature"><div class="hero-feature-dot"></div>Skill Gap Analysis</div>
          <div class="hero-feature"><div class="hero-feature-dot"></div>Learning Recommendations</div>
          <div class="hero-feature"><div class="hero-feature-dot"></div>Analysis History</div>
        </div>
      </div>
    </div>

    <!-- LOGIN PAGE -->
    <div id="page-login" class="page">
      <div class="auth-page">
        <div class="auth-bg-orb auth-bg-orb-1"></div>
        <div class="auth-bg-orb auth-bg-orb-2"></div>
        <div class="auth-card">
          <div class="auth-header">
            <div class="auth-icon">🔐</div>
            <h1 class="auth-title">Welcome back</h1>
            <p class="auth-subtitle">Sign in to your SkillBridge account</p>
          </div>
          <div id="login-alert"></div>
          <form id="login-form" onsubmit="window.sbLoginSubmit(event)">
            <div class="form-group">
              <label class="form-label" for="login-email">Email Address</label>
              <input id="login-email" type="email" class="form-input" placeholder="you@example.com" required autocomplete="email">
            </div>
            <div class="form-group">
              <label class="form-label" for="login-password">Password</label>
              <input id="login-password" type="password" class="form-input" placeholder="••••••••" required autocomplete="current-password">
            </div>
            <button id="login-btn" type="submit" class="btn btn-primary btn-block" style="margin-top:0.5rem">
              Sign In
            </button>
          </form>
          <div class="auth-switch">
            Don't have an account? <span class="auth-switch-link" onclick="window.sbNav('register')">Create one</span>
          </div>
        </div>
      </div>
    </div>

    <!-- REGISTER PAGE -->
    <div id="page-register" class="page">
      <div class="auth-page">
        <div class="auth-bg-orb auth-bg-orb-1"></div>
        <div class="auth-bg-orb auth-bg-orb-2"></div>
        <div class="auth-card">
          <div class="auth-header">
            <div class="auth-icon">✨</div>
            <h1 class="auth-title">Create Account</h1>
            <p class="auth-subtitle">Join SkillBridge and supercharge your career</p>
          </div>
          <div id="register-alert"></div>
          <form id="register-form" onsubmit="window.sbRegisterSubmit(event)">
            <div class="form-group">
              <label class="form-label" for="reg-name">Full Name</label>
              <input id="reg-name" type="text" class="form-input" placeholder="Kaviya Priya" required minlength="2">
            </div>
            <div class="form-group">
              <label class="form-label" for="reg-email">Email Address</label>
              <input id="reg-email" type="email" class="form-input" placeholder="you@example.com" required autocomplete="email">
            </div>
            <div class="form-group">
              <label class="form-label" for="reg-password">Password</label>
              <input id="reg-password" type="password" class="form-input" placeholder="Min. 6 characters" required minlength="6" autocomplete="new-password">
            </div>
            <div class="form-group">
              <label class="form-label" for="reg-role">Target Role <span style="color:var(--text-muted);font-weight:400">(optional)</span></label>
              <input id="reg-role" type="text" class="form-input" placeholder="e.g. Full Stack Developer">
            </div>
            <button id="register-btn" type="submit" class="btn btn-primary btn-block" style="margin-top:0.5rem">
              Create Account
            </button>
          </form>
          <div class="auth-switch">
            Already have an account? <span class="auth-switch-link" onclick="window.sbNav('login')">Sign in</span>
          </div>
        </div>
      </div>
    </div>

    <!-- DASHBOARD PAGE -->
    <div id="page-dashboard" class="page">
      <div class="main-content">
        <div class="page-header">
          <h1 class="page-title" id="dash-greeting">Welcome back! 👋</h1>
          <p class="page-subtitle">Here's your career progress at a glance</p>
        </div>
        <div class="stats-grid" id="dash-stats">
          <div class="stat-card purple">
            <div class="stat-icon">🔬</div>
            <div class="stat-value" id="stat-total">—</div>
            <div class="stat-label">Total Analyses</div>
          </div>
          <div class="stat-card teal">
            <div class="stat-icon">🎯</div>
            <div class="stat-value" id="stat-avg">—</div>
            <div class="stat-label">Avg. Match %</div>
          </div>
          <div class="stat-card orange">
            <div class="stat-icon">⭐</div>
            <div class="stat-value" id="stat-best">—</div>
            <div class="stat-label">Best Score</div>
          </div>
          <div class="stat-card green">
            <div class="stat-icon">📚</div>
            <div class="stat-value" id="stat-skills">—</div>
            <div class="stat-label">Skills Identified</div>
          </div>
        </div>

        <div class="grid-2">
          <div class="card">
            <div class="card-header">
              <h2 class="card-title">🔥 Top Skills Found</h2>
            </div>
            <div id="dash-top-skills">
              <div style="color:var(--text-muted);font-size:0.875rem">Loading...</div>
            </div>
          </div>
          <div class="card">
            <div class="card-header">
              <h2 class="card-title">📉 Most Missing Skills</h2>
            </div>
            <div id="dash-missing-skills">
              <div style="color:var(--text-muted);font-size:0.875rem">Loading...</div>
            </div>
          </div>
        </div>

        <div class="card mt-3">
          <div class="card-header">
            <h2 class="card-title">🕐 Recent Analyses</h2>
            <button class="btn btn-secondary" style="padding:0.4rem 0.875rem;font-size:0.8125rem" onclick="window.sbNav('history')">View All</button>
          </div>
          <div id="dash-recent"></div>
        </div>

        <div style="margin-top:1.5rem;text-align:center">
          <button class="btn btn-primary" style="padding:0.875rem 2rem;font-size:1rem" onclick="window.sbNav('analyze')">
            ➕ New Analysis
          </button>
        </div>
      </div>
    </div>

    <!-- ANALYZE PAGE -->
    <div id="page-analyze" class="page">
      <div class="main-content">
        <div class="page-header">
          <h1 class="page-title">🔬 Analyze Your Resume</h1>
          <p class="page-subtitle">Choose an analysis mode — match against a standard job role or paste a custom job description</p>
        </div>

        <!-- MODE SWITCHER TABS -->
        <div style="display:flex;gap:0;border:1px solid var(--border);border-radius:var(--radius-md);overflow:hidden;margin-bottom:1.5rem;max-width:480px">
          <button id="tab-job-role" onclick="window.sbSwitchMode('job_role')"
            style="flex:1;padding:0.75rem 1rem;background:var(--primary);color:#fff;border:none;font-family:var(--font);font-size:0.9rem;font-weight:600;cursor:pointer;transition:all 0.2s">
            🏢 Job Role
          </button>
          <button id="tab-custom-jd" onclick="window.sbSwitchMode('custom_jd')"
            style="flex:1;padding:0.75rem 1rem;background:var(--bg-elevated);color:var(--text-secondary);border:none;font-family:var(--font);font-size:0.9rem;font-weight:600;cursor:pointer;transition:all 0.2s">
            📋 Custom Job Description
          </button>
        </div>

        <!-- ═══ MODE A: JOB ROLE ═══ -->
        <div id="mode-job-role">
          <div class="analyze-grid">
            <div>
              <div class="card mb-2">
                <h2 class="card-title mb-2">1. Upload Resume</h2>
                <div class="upload-zone" id="upload-zone" onclick="document.getElementById('file-input').click()" ondragover="window.sbDragOver(event)" ondrop="window.sbDrop(event)" ondragleave="window.sbDragLeave(event)">
                  <span class="upload-icon">📄</span>
                  <div class="upload-title">Drop your PDF here, or click to browse</div>
                  <div class="upload-subtitle">Maximum file size: 10 MB • PDF only</div>
                  <div id="file-info" class="upload-file-info" style="display:none">
                    <span>📎</span>
                    <span id="file-name-display">No file selected</span>
                  </div>
                </div>
                <input type="file" id="file-input" class="upload-input" accept=".pdf" onchange="window.sbFileChange(event)">
              </div>

              <div class="card">
                <h2 class="card-title mb-2">2. Select Target Role</h2>
                <div class="form-group">
                  <label class="form-label" for="role-select">Job Role</label>
                  <select id="role-select" class="form-select" disabled>
                    <option value="">⏳ Loading roles...</option>
                  </select>
                  <div id="role-select-error" style="display:none" class="alert error" style="margin-top:0.5rem"></div>
                </div>
                <div id="role-details" style="display:none">
                  <div id="role-description" style="font-size:0.875rem;color:var(--text-secondary);line-height:1.6;margin-bottom:1rem;padding:0.75rem;background:var(--bg-elevated);border-radius:var(--radius-sm);border-left:3px solid var(--primary)"></div>
                  <div style="display:flex;gap:1.5rem;margin-bottom:0.875rem;font-size:0.8125rem;color:var(--text-muted)">
                    <span id="role-category-badge"></span>
                    <span id="role-experience-badge"></span>
                  </div>
                  <div class="section-title">Required Skills</div>
                  <div class="skill-tags" id="role-required-skills" style="margin-bottom:0.875rem"></div>
                  <div class="section-title" id="role-optional-title">Optional Skills</div>
                  <div class="skill-tags" id="role-optional-skills"></div>
                </div>
              </div>
            </div>

            <div class="card" style="align-self:start">
              <h2 class="card-title mb-2">3. Run Analysis</h2>
              <div id="analyze-alert"></div>
              <p style="color:var(--text-secondary);font-size:0.875rem;margin-bottom:1.5rem;line-height:1.7">
                Compare your resume against a predefined job role with required and optional skills already configured.
              </p>
              <div style="display:flex;flex-direction:column;gap:0.75rem;margin-bottom:1.5rem">
                <div style="display:flex;align-items:center;gap:0.75rem;font-size:0.875rem;color:var(--text-secondary)">
                  <span style="color:var(--accent)">✓</span> Extracts 40+ technical skills
                </div>
                <div style="display:flex;align-items:center;gap:0.75rem;font-size:0.875rem;color:var(--text-secondary)">
                  <span style="color:var(--accent)">✓</span> Calculates skill match percentage
                </div>
                <div style="display:flex;align-items:center;gap:0.75rem;font-size:0.875rem;color:var(--text-secondary)">
                  <span style="color:var(--accent)">✓</span> Generates learning recommendations
                </div>
                <div style="display:flex;align-items:center;gap:0.75rem;font-size:0.875rem;color:var(--text-secondary)">
                  <span style="color:var(--accent)">✓</span> Saves to your history
                </div>
              </div>
              <button id="analyze-btn" class="btn btn-primary btn-block" onclick="window.sbRunAnalysis()">
                🚀 Analyze Resume
              </button>
            </div>
          </div>
        </div>

        <!-- ═══ MODE B: CUSTOM JD ═══ -->
        <div id="mode-custom-jd" style="display:none">
          <div class="analyze-grid">
            <div>
              <!-- PDF Upload (shared, but re-rendered for this mode) -->
              <div class="card mb-2">
                <h2 class="card-title mb-2">1. Upload Resume</h2>
                <div class="upload-zone" id="upload-zone-jd" onclick="document.getElementById('file-input-jd').click()" ondragover="window.sbDragOver2(event)" ondrop="window.sbDrop2(event)" ondragleave="window.sbDragLeave2(event)">
                  <span class="upload-icon">📄</span>
                  <div class="upload-title">Drop your PDF here, or click to browse</div>
                  <div class="upload-subtitle">Maximum file size: 10 MB • PDF only</div>
                  <div id="file-info-jd" class="upload-file-info" style="display:none">
                    <span>📎</span>
                    <span id="file-name-display-jd">No file selected</span>
                  </div>
                </div>
                <input type="file" id="file-input-jd" class="upload-input" accept=".pdf" onchange="window.sbFileChange2(event)">
              </div>

              <!-- JD Metadata -->
              <div class="card">
                <h2 class="card-title mb-2">2. Job Metadata <span style="color:var(--text-muted);font-weight:400;font-size:0.85rem">(Optional)</span></h2>
                <div class="form-group">
                  <label class="form-label" for="jd-job-title">Job Title</label>
                  <input id="jd-job-title" type="text" class="form-input" placeholder="e.g. Senior Java Developer" maxlength="120">
                </div>
                <div class="form-group">
                  <label class="form-label" for="jd-company">Company Name</label>
                  <input id="jd-company" type="text" class="form-input" placeholder="e.g. Infosys, TCS, Wipro" maxlength="100">
                </div>
              </div>
            </div>

            <div>
              <!-- JD Textarea -->
              <div class="card mb-2">
                <h2 class="card-title mb-2">3. Paste Job Description</h2>
                <div class="form-group" style="margin-bottom:0">
                  <label class="form-label" for="jd-textarea">Job Description</label>
                  <textarea id="jd-textarea" class="form-input" rows="12"
                    placeholder="Paste the full job description copied from LinkedIn, Naukri, Indeed, or any job portal here..."
                    style="resize:vertical;min-height:220px;font-size:0.875rem;line-height:1.6"
                    maxlength="20000"
                    oninput="window.sbJDCharCount(this)"
                  ></textarea>
                  <div style="text-align:right;font-size:0.75rem;color:var(--text-muted);margin-top:0.25rem">
                    <span id="jd-char-count">0</span> / 20,000 characters
                  </div>
                </div>
              </div>

              <!-- Analyze Button -->
              <div class="card" style="align-self:start">
                <div id="jd-alert"></div>
                <p style="color:var(--text-secondary);font-size:0.875rem;margin-bottom:1.25rem;line-height:1.7">
                  Our engine will parse the pasted JD, identify required and preferred skills, compare against your resume, and generate a prioritized learning plan.
                </p>
                <div style="display:flex;flex-direction:column;gap:0.625rem;margin-bottom:1.25rem">
                  <div style="display:flex;align-items:center;gap:0.75rem;font-size:0.875rem;color:var(--text-secondary)">
                    <span style="color:var(--accent)">✓</span> Identifies required vs preferred skills
                  </div>
                  <div style="display:flex;align-items:center;gap:0.75rem;font-size:0.875rem;color:var(--text-secondary)">
                    <span style="color:var(--accent)">✓</span> Works with LinkedIn, Naukri, Indeed JDs
                  </div>
                  <div style="display:flex;align-items:center;gap:0.75rem;font-size:0.875rem;color:var(--text-secondary)">
                    <span style="color:var(--accent)">✓</span> Shows required & preferred match %
                  </div>
                  <div style="display:flex;align-items:center;gap:0.75rem;font-size:0.875rem;color:var(--text-secondary)">
                    <span style="color:var(--accent)">✓</span> Extracts experience requirements
                  </div>
                </div>
                <button id="jd-analyze-btn" class="btn btn-accent btn-block" onclick="window.sbRunJDAnalysis()">
                  🎯 Analyze Job Match
                </button>
              </div>
            </div>
          </div>
        </div>

      </div>
    </div>

    <!-- JD RESULT PAGE -->
    <div id="page-jd-result" class="page">
      <div class="main-content">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:1.5rem">
          <div>
            <h1 class="page-title">🎯 Job Match Results</h1>
            <p class="page-subtitle" id="jd-result-date"></p>
          </div>
          <div style="display:flex;gap:0.75rem">
            <button class="btn btn-secondary" onclick="window.sbNav('analyze')">New Analysis</button>
            <button class="btn btn-primary" onclick="window.sbNav('history')">View History</button>
          </div>
        </div>
        <div id="jd-result-content"></div>
      </div>
    </div>

    <!-- RESULT PAGE -->
    <div id="page-result" class="page">
      <div class="main-content">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:1.5rem">
          <div>
            <h1 class="page-title">📊 Analysis Results</h1>
            <p class="page-subtitle" id="result-date"></p>
          </div>
          <div style="display:flex;gap:0.75rem">
            <button class="btn btn-secondary" onclick="window.sbNav('analyze')">New Analysis</button>
            <button class="btn btn-primary" onclick="window.sbNav('history')">View History</button>
          </div>
        </div>

        <div class="result-summary" id="result-summary"></div>

        <div class="result-grid">
          <div>
            <div class="card mb-2">
              <div class="card-header">
                <h2 class="card-title">✅ Matched Skills</h2>
                <span class="badge badge-teal" id="matched-count">0</span>
              </div>
              <div class="skill-tags" id="result-matched"></div>
            </div>
            <div class="card">
              <div class="card-header">
                <h2 class="card-title">❌ Missing Skills</h2>
                <span class="badge badge-purple" id="missing-count">0</span>
              </div>
              <div class="skill-tags" id="result-missing"></div>
            </div>
          </div>

          <div>
            <div class="card mb-2">
              <div class="card-header">
                <h2 class="card-title">🔍 All Extracted Skills</h2>
                <span class="badge badge-purple" id="extracted-count">0</span>
              </div>
              <div class="skill-tags" id="result-extracted"></div>
            </div>
            <div class="card">
              <div class="card-header">
                <h2 class="card-title">📈 Match Progress</h2>
              </div>
              <div id="result-progress"></div>
            </div>
          </div>
        </div>

        <div class="card mt-3">
          <div class="card-header">
            <h2 class="card-title">💡 Learning Recommendations</h2>
            <span class="badge badge-purple" id="rec-count">0</span>
          </div>
          <div id="result-recommendations"></div>
        </div>
      </div>
    </div>

    <!-- HISTORY PAGE -->
    <div id="page-history" class="page">
      <div class="main-content">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:2rem">
          <div>
            <h1 class="page-title">📋 Analysis History</h1>
            <p class="page-subtitle">All your previous resume analyses</p>
          </div>
          <button class="btn btn-primary" onclick="window.sbNav('analyze')">➕ New Analysis</button>
        </div>
        <div id="history-list"></div>
      </div>
    </div>
  `

  setupGlobalHandlers()
}

// ===== GLOBAL HANDLERS =====
function setupGlobalHandlers() {
  ;(window as any).sbNav = (page: string) => {
    if ((page === 'dashboard' || page === 'analyze' || page === 'history' || page === 'result') && !currentUser) {
      showPage('login')
      return
    }
    showPage(page as Page)
  }
  ;(window as any).sbLogout = logout
  ;(window as any).sbLoginSubmit = handleLoginSubmit
  ;(window as any).sbRegisterSubmit = handleRegisterSubmit
  ;(window as any).sbFileChange = handleFileChange
  ;(window as any).sbDragOver = handleDragOver
  ;(window as any).sbDrop = handleDrop
  ;(window as any).sbDragLeave = handleDragLeave
  ;(window as any).sbRunAnalysis = runAnalysis
  ;(window as any).sbViewResult = viewResultById
  // JD mode handlers
  ;(window as any).sbSwitchMode = switchMode
  ;(window as any).sbFileChange2 = handleFileChangeJD
  ;(window as any).sbDragOver2 = (e: DragEvent) => { e.preventDefault(); document.getElementById('upload-zone-jd')?.classList.add('drag-over') }
  ;(window as any).sbDrop2 = (e: DragEvent) => { e.preventDefault(); document.getElementById('upload-zone-jd')?.classList.remove('drag-over'); const f = e.dataTransfer?.files[0]; if (f) setFileJD(f) }
  ;(window as any).sbDragLeave2 = (e: DragEvent) => { e.preventDefault(); document.getElementById('upload-zone-jd')?.classList.remove('drag-over') }
  ;(window as any).sbRunJDAnalysis = runJDAnalysis
  ;(window as any).sbJDCharCount = (el: HTMLTextAreaElement) => { const c = document.getElementById('jd-char-count'); if (c) c.textContent = String(el.value.length) }
}

// ===== AUTH HANDLERS =====
async function handleLoginSubmit(e: Event) {
  e.preventDefault()
  const email = (document.getElementById('login-email') as HTMLInputElement).value.trim()
  const password = (document.getElementById('login-password') as HTMLInputElement).value
  const btn = document.getElementById('login-btn')!
  const alertEl = document.getElementById('login-alert')!

  alertEl.innerHTML = ''
  btn.innerHTML = '<span class="spinner"></span> Signing in...'
  btn.setAttribute('disabled', 'true')

  try {
    await login(email, password)
    updateNavbar()
    showPage('dashboard')
    showToast(`Welcome back, ${currentUser!.name.split(' ')[0]}! 👋`, 'success')
  } catch (err: any) {
    alertEl.innerHTML = `<div class="alert error">⚠️ ${escHtml(err.message)}</div>`
  } finally {
    btn.innerHTML = 'Sign In'
    btn.removeAttribute('disabled')
  }
}

async function handleRegisterSubmit(e: Event) {
  e.preventDefault()
  const name = (document.getElementById('reg-name') as HTMLInputElement).value.trim()
  const email = (document.getElementById('reg-email') as HTMLInputElement).value.trim()
  const password = (document.getElementById('reg-password') as HTMLInputElement).value
  const targetRole = (document.getElementById('reg-role') as HTMLInputElement).value.trim()
  const btn = document.getElementById('register-btn')!
  const alertEl = document.getElementById('register-alert')!

  alertEl.innerHTML = ''
  btn.innerHTML = '<span class="spinner"></span> Creating account...'
  btn.setAttribute('disabled', 'true')

  try {
    await register(name, email, password, targetRole || undefined)
    updateNavbar()
    showPage('dashboard')
    showToast(`Welcome to SkillBridge, ${currentUser!.name.split(' ')[0]}! 🎉`, 'success')
  } catch (err: any) {
    alertEl.innerHTML = `<div class="alert error">⚠️ ${escHtml(err.message)}</div>`
  } finally {
    btn.innerHTML = 'Create Account'
    btn.removeAttribute('disabled')
  }
}

// ===== NAVBAR =====
function updateNavbar() {
  if (!currentUser) return
  const avatarEl = document.getElementById('user-avatar')
  const nameEl = document.getElementById('user-name-display')
  if (avatarEl) avatarEl.textContent = getUserInitials(currentUser.name)
  if (nameEl) nameEl.textContent = currentUser.name.split(' ')[0]
}

// ===== FILE UPLOAD =====
function handleFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  if (input.files && input.files[0]) setFile(input.files[0])
}

function handleDragOver(e: DragEvent) {
  e.preventDefault()
  document.getElementById('upload-zone')!.classList.add('drag-over')
}

function handleDragLeave(e: DragEvent) {
  e.preventDefault()
  document.getElementById('upload-zone')!.classList.remove('drag-over')
}

function handleDrop(e: DragEvent) {
  e.preventDefault()
  const zone = document.getElementById('upload-zone')!
  zone.classList.remove('drag-over')
  const file = e.dataTransfer?.files[0]
  if (file) setFile(file)
}

function setFile(file: File) {
  if (!file.name.toLowerCase().endsWith('.pdf')) {
    showToast('Only PDF files are supported', 'error')
    return
  }
  if (file.size > 10 * 1024 * 1024) {
    showToast('File size exceeds 10 MB limit', 'error')
    return
  }
  selectedFile = file
  const zone = document.getElementById('upload-zone')!
  const info = document.getElementById('file-info')!
  const nameDisplay = document.getElementById('file-name-display')!
  zone.classList.add('has-file')
  info.style.display = 'flex'
  nameDisplay.textContent = `${file.name} (${formatFileSize(file.size)})`
  showToast('Resume uploaded ✓', 'success')
}

// ===== ANALYZE PAGE INIT =====
async function initAnalyzePage() {
  selectedFile = null

  // Reset upload zone
  const zone = document.getElementById('upload-zone')
  if (zone) zone.className = 'upload-zone'
  const info = document.getElementById('file-info')
  if (info) info.style.display = 'none'

  // Reset role details panel
  const roleDetails = document.getElementById('role-details')
  if (roleDetails) roleDetails.style.display = 'none'

  const select = document.getElementById('role-select') as HTMLSelectElement
  const errorEl = document.getElementById('role-select-error') as HTMLElement

  // Reset error state
  errorEl.style.display = 'none'
  errorEl.textContent = ''

  // Show loading state
  select.innerHTML = '<option value="">⏳ Loading job roles...</option>'
  select.disabled = true

  // Invalidate cache so we always fetch fresh on page open
  jobRoles = []

  try {
    const roles = await fetchJobRoles()

    if (roles.length === 0) {
      select.innerHTML = '<option value="">⚠️ No job roles available</option>'
      select.disabled = true
      errorEl.textContent = '⚠️ No job roles are configured. Please contact the administrator.'
      errorEl.style.display = 'block'
      return
    }

    select.innerHTML = '<option value="">— Select a job role —</option>'
    roles.forEach(r => {
      const opt = document.createElement('option')
      opt.value = String(r.id)
      opt.textContent = `${r.title} (${r.category})`
      select.appendChild(opt)
    })
    select.disabled = false

    // Remove existing listener before re-adding to avoid duplicates
    const newSelect = select.cloneNode(true) as HTMLSelectElement
    select.parentNode!.replaceChild(newSelect, select)
    newSelect.addEventListener('change', () => {
      const val = parseInt(newSelect.value)
      if (!isNaN(val) && val > 0) updateRoleDetails(val)
      else {
        const d = document.getElementById('role-details')
        if (d) d.style.display = 'none'
      }
    })

  } catch (err: any) {
    select.innerHTML = '<option value="">⚠️ Failed to load roles</option>'
    select.disabled = true
    errorEl.textContent = `⚠️ Could not load job roles: ${err.message}. Is the backend running at ${API_BASE}?`
    errorEl.style.display = 'block'
    console.error('fetchJobRoles error:', err)
  }
}

function updateRoleDetails(roleId: number) {
  const role = jobRoles.find(r => r.id === roleId)
  const container = document.getElementById('role-details')!

  if (!role) {
    container.style.display = 'none'
    return
  }

  container.style.display = 'block'

  // Description
  const descEl = document.getElementById('role-description')!
  descEl.textContent = role.description || `${role.title} — no description available.`

  // Category / experience badges
  const catEl = document.getElementById('role-category-badge')!
  catEl.innerHTML = `🏷️ <strong style="color:var(--primary-light)">${escHtml(role.category)}</strong>`
  const expEl = document.getElementById('role-experience-badge')!
  expEl.innerHTML = role.min_experience
    ? `⏱️ <strong style="color:var(--text-secondary)">${escHtml(role.min_experience)}</strong>`
    : ''

  // Required skills
  const reqEl = document.getElementById('role-required-skills')!
  reqEl.innerHTML = role.required_skills.length > 0
    ? role.required_skills.map(s => `<span class="skill-tag neutral">${escHtml(s)}</span>`).join('')
    : '<span style="color:var(--text-muted);font-size:0.8125rem">None specified</span>'

  // Optional skills
  const optTitle = document.getElementById('role-optional-title')!
  const optEl = document.getElementById('role-optional-skills')!
  if (role.optional_skills && role.optional_skills.length > 0) {
    optTitle.style.display = 'block'
    optEl.innerHTML = role.optional_skills.map(s => `<span class="skill-tag" style="background:rgba(0,212,170,0.08);color:var(--accent);border:1px solid rgba(0,212,170,0.2)">${escHtml(s)}</span>`).join('')
  } else {
    optTitle.style.display = 'none'
    optEl.innerHTML = ''
  }
}

// ===== RUN ANALYSIS =====
async function runAnalysis() {
  const alertEl = document.getElementById('analyze-alert')!
  const select = document.getElementById('role-select') as HTMLSelectElement
  const roleId = parseInt(select.value)

  alertEl.innerHTML = ''

  if (!selectedFile) {
    alertEl.innerHTML = '<div class="alert error">⚠️ Please upload a PDF resume first.</div>'
    return
  }

  if (!roleId) {
    alertEl.innerHTML = '<div class="alert error">⚠️ Please select a target job role.</div>'
    return
  }

  // Show loading
  const overlay = document.getElementById('loading-overlay')!
  const loadingText = document.getElementById('loading-text')!
  overlay.style.display = 'flex'
  loadingText.textContent = 'Extracting skills from your resume...'

  setTimeout(() => { loadingText.textContent = 'Calculating skill gap...' }, 1200)
  setTimeout(() => { loadingText.textContent = 'Generating recommendations...' }, 2400)

  try {
    const result = await analyzeResume(selectedFile, roleId)
    currentResult = result
    overlay.style.display = 'none'
    showPage('result')
    renderResult(result)
    showToast('Analysis complete! 🎉', 'success')
  } catch (err: any) {
    overlay.style.display = 'none'
    alertEl.innerHTML = `<div class="alert error">⚠️ ${escHtml(err.message)}</div>`
  }
}

// ===== MODE SWITCHER =====
function switchMode(mode: 'job_role' | 'custom_jd') {
  analyzeMode = mode
  const modeA = document.getElementById('mode-job-role')!
  const modeB = document.getElementById('mode-custom-jd')!
  const tabA = document.getElementById('tab-job-role')!
  const tabB = document.getElementById('tab-custom-jd')!

  if (mode === 'job_role') {
    modeA.style.display = 'block'
    modeB.style.display = 'none'
    tabA.style.background = 'var(--primary)'
    tabA.style.color = '#fff'
    tabB.style.background = 'var(--bg-elevated)'
    tabB.style.color = 'var(--text-secondary)'
  } else {
    modeA.style.display = 'none'
    modeB.style.display = 'block'
    tabA.style.background = 'var(--bg-elevated)'
    tabA.style.color = 'var(--text-secondary)'
    tabB.style.background = 'var(--primary)'
    tabB.style.color = '#fff'
  }
}

// ===== JD FILE HANDLERS =====
let selectedFileJD: File | null = null

function setFileJD(file: File) {
  if (!file.name.toLowerCase().endsWith('.pdf')) {
    showToast('Only PDF files are supported', 'error')
    return
  }
  if (file.size > 10 * 1024 * 1024) {
    showToast('File size exceeds 10 MB limit', 'error')
    return
  }
  selectedFileJD = file
  const zone = document.getElementById('upload-zone-jd')!
  const info = document.getElementById('file-info-jd')!
  const nameDisplay = document.getElementById('file-name-display-jd')!
  zone.classList.add('has-file')
  info.style.display = 'flex'
  nameDisplay.textContent = `${file.name} (${formatFileSize(file.size)})`
  showToast('Resume uploaded ✓', 'success')
}

function handleFileChangeJD(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (file) setFileJD(file)
}

// ===== RUN JD ANALYSIS =====
async function runJDAnalysis() {
  const alertEl = document.getElementById('jd-alert')!
  const jdTextEl = document.getElementById('jd-textarea') as HTMLTextAreaElement
  const jobTitleEl = document.getElementById('jd-job-title') as HTMLInputElement
  const companyEl = document.getElementById('jd-company') as HTMLInputElement

  alertEl.innerHTML = ''

  if (!selectedFileJD) {
    alertEl.innerHTML = '<div class="alert error">⚠️ Please upload a PDF resume first.</div>'
    return
  }
  if (!jdTextEl.value.trim()) {
    alertEl.innerHTML = '<div class="alert error">⚠️ Please paste a job description before analyzing.</div>'
    return
  }

  const overlay = document.getElementById('loading-overlay')!
  const loadingText = document.getElementById('loading-text')!
  overlay.style.display = 'flex'
  loadingText.textContent = 'Extracting skills from your resume...'
  setTimeout(() => { loadingText.textContent = 'Parsing job description...' }, 1000)
  setTimeout(() => { loadingText.textContent = 'Comparing and generating recommendations...' }, 2000)

  try {
    const result = await analyzeJD(
      selectedFileJD,
      jdTextEl.value.trim(),
      jobTitleEl.value.trim(),
      companyEl.value.trim()
    )
    currentJDResult = result
    overlay.style.display = 'none'
    showPage('jd-result')
    renderJDResult(result)
    showToast('Job match analysis complete! 🎯', 'success')
  } catch (err: any) {
    overlay.style.display = 'none'
    alertEl.innerHTML = `<div class="alert error">⚠️ ${escHtml(err.message)}</div>`
  }
}

// ===== RENDER JD RESULT =====
function renderJDResult(r: CustomJDResult) {
  const scoreCls = getScoreClass(r.required_match_percentage)
  const ratingCls = getRatingClass(r.rating)

  document.getElementById('jd-result-date')!.textContent =
    `Analyzed on ${formatDate(r.created_at)} · ${r.filename}`

  const skillTag = (s: string, cls: string, prefix = '') =>
    `<span class="skill-tag ${cls}">${prefix ? prefix + ' ' : ''}${escHtml(s)}</span>`

  const recCards = r.recommendations.length === 0
    ? `<div class="empty-state" style="padding:2rem">
        <span class="empty-icon" style="font-size:2.5rem">🎯</span>
        <p class="empty-title">No recommendations needed</p>
        <p class="empty-text">You already have all the required skills!</p>
      </div>`
    : `<div class="rec-list">${r.recommendations.map(rec => `
        <div class="rec-card">
          <div class="rec-header">
            <span class="rec-skill">${escHtml(rec.skill)}</span>
            <span class="priority-badge ${rec.priority.toLowerCase()}">${escHtml(rec.priority)}</span>
          </div>
          <p class="rec-reason">${escHtml(rec.reason)}</p>
          <div class="rec-topics">
            ${rec.recommended_topics.map(t => `<span class="rec-topic">${escHtml(t)}</span>`).join('')}
          </div>
        </div>`).join('')}</div>`

  const expSection = r.experience_requirements.length > 0
    ? `<div class="card mb-2">
        <h3 class="card-title mb-2">📋 Experience & Qualification Requirements</h3>
        <ul style="margin:0;padding-left:1.25rem;color:var(--text-secondary);font-size:0.875rem;line-height:1.9">
          ${r.experience_requirements.map(e => `<li>${escHtml(e)}</li>`).join('')}
        </ul>
      </div>`
    : ''

  const preferredSection = r.jd_preferred_skills.length > 0
    ? `<div style="margin-top:1rem">
        <div class="section-title">Preferred Skills (Bonus)</div>
        <div class="skill-tags" style="margin-bottom:0.5rem">
          ${r.jd_preferred_skills.map(s =>
            r.matched_preferred.includes(s)
              ? skillTag(s, 'matched', '✓')
              : skillTag(s, '', '')
          ).join('')}
        </div>
        ${r.preferred_match_percentage !== undefined && r.preferred_match_percentage !== null
          ? `<p style="font-size:0.8125rem;color:var(--text-muted);margin:0">
               Preferred match: <strong style="color:var(--accent)">${r.preferred_match_percentage.toFixed(1)}%</strong>
               (${r.matched_preferred.length} of ${r.jd_preferred_skills.length} preferred skills matched — this score is separate from the required-skill match above)
             </p>`
          : ''}
      </div>`
    : ''

  const msgBanner = r.message
    ? `<div class="alert info mb-2">${escHtml(r.message)}</div>`
    : ''

  document.getElementById('jd-result-content')!.innerHTML = `
    ${msgBanner}

    <!-- HERO SCORE CARD -->
    <div class="result-hero card mb-2" style="text-align:center;padding:2rem">
      <div style="font-size:0.8125rem;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.05em;margin-bottom:0.5rem">
        Required Skills Match
      </div>
      <div class="result-score ${scoreCls}" style="font-size:3.5rem;font-weight:800;line-height:1">
        ${r.required_match_percentage.toFixed(1)}%
      </div>
      <div style="margin:0.75rem 0 0.25rem;font-size:1.125rem;font-weight:600;color:var(--text-primary)">
        ${escHtml(r.job_title)}${r.company_name ? ` · <span style="color:var(--text-secondary)">${escHtml(r.company_name)}</span>` : ''}
      </div>
      <div style="margin:0.5rem 0 1rem">
        <span class="rating-badge ${ratingCls}">${escHtml(r.rating)}</span>
      </div>
      <div style="display:flex;justify-content:center;gap:2rem;font-size:0.875rem;color:var(--text-secondary)">
        <span>✅ Matched Required: <strong style="color:var(--text-primary)">${r.matched_required.length}</strong></span>
        <span>❌ Missing Required: <strong style="color:var(--text-primary)">${r.missing_required.length}</strong></span>
        <span>🔍 Resume Skills: <strong style="color:var(--text-primary)">${r.resume_skills.length}</strong></span>
      </div>
      <div class="progress-wrap" style="margin-top:1.25rem">
        <div class="progress-bar-track">
          <div class="progress-bar-fill" id="jd-prog-bar" style="width:0%"></div>
        </div>
      </div>
    </div>

    <div class="result-grid" style="display:grid;grid-template-columns:1fr 1fr;gap:1.25rem;margin-bottom:1.25rem">
      <!-- Required Skills from JD -->
      <div class="card">
        <h3 class="card-title mb-2">🎯 Required Skills from JD</h3>
        <div class="skill-tags">
          ${r.jd_required_skills.length > 0
            ? r.jd_required_skills.map(s =>
                r.matched_required.includes(s)
                  ? skillTag(s, 'matched', '✓')
                  : skillTag(s, 'missing', '✗')
              ).join('')
            : '<span style="color:var(--text-muted);font-size:0.875rem">No required skills identified in JD</span>'
          }
        </div>
        ${preferredSection}
      </div>

      <!-- Resume Skills -->
      <div class="card">
        <h3 class="card-title mb-2">📄 Your Resume Skills (${r.resume_skills.length})</h3>
        <div class="skill-tags">
          ${r.resume_skills.length > 0
            ? r.resume_skills.map(s => skillTag(s, 'extracted')).join('')
            : '<span style="color:var(--text-muted);font-size:0.875rem">No skills found in resume</span>'
          }
        </div>
      </div>
    </div>

    <!-- Missing Required -->
    ${r.missing_required.length > 0 ? `
    <div class="card mb-2">
      <h3 class="card-title mb-2">❌ Missing Required Skills (${r.missing_required.length})</h3>
      <div class="skill-tags">
        ${r.missing_required.map(s => skillTag(s, 'missing', '✗')).join('')}
      </div>
    </div>` : `
    <div class="card mb-2" style="border-color:var(--success)">
      <h3 class="card-title mb-2" style="color:var(--success)">🎉 All Required Skills Matched!</h3>
      <p style="color:var(--text-secondary);font-size:0.875rem;margin:0">
        Your resume covers all the required skills for this role.
      </p>
    </div>`}

    ${expSection}

    <!-- Recommendations -->
    <div class="card">
      <h3 class="card-title mb-2">📚 Learning Recommendations (${r.recommendations.length})</h3>
      ${recCards}
    </div>
  `

  // Animate progress bar
  setTimeout(() => {
    const bar = document.getElementById('jd-prog-bar')
    if (bar) bar.style.width = `${Math.min(100, r.required_match_percentage)}%`
  }, 120)
}

// ===== RENDER RESULT =====

function renderResult(r: AnalysisResult) {
  const ratingCls = getRatingClass(r.rating)
  const scoreCls = getScoreClass(r.match_percentage)

  // Summary
  document.getElementById('result-summary')!.innerHTML = `
    <div class="result-score">${r.match_percentage.toFixed(1)}%</div>
    <div class="result-role">${escHtml(r.target_role)}</div>
    <div class="result-filename">📎 ${escHtml(r.filename)} · ${formatFileSize(r.file_size)}</div>
    ${r.message ? `<div class="alert info mt-2" style="text-align:left;margin-top:1rem">${escHtml(r.message)}</div>` : ''}
    <div style="margin-top:1rem">
      <span class="rating-badge ${ratingCls}">${escHtml(r.rating)}</span>
    </div>
  `

  document.getElementById('result-date')!.textContent = `Analyzed on ${formatDate(r.created_at)}`

  // Matched
  const matchedEl = document.getElementById('result-matched')!
  document.getElementById('matched-count')!.textContent = String(r.matched_skills.length)
  matchedEl.innerHTML = r.matched_skills.length > 0
    ? r.matched_skills.map(s => `<span class="skill-tag matched">✓ ${escHtml(s)}</span>`).join('')
    : '<span style="color:var(--text-muted);font-size:0.875rem">No matching skills found</span>'

  // Missing
  const missingEl = document.getElementById('result-missing')!
  document.getElementById('missing-count')!.textContent = String(r.missing_skills.length)
  missingEl.innerHTML = r.missing_skills.length > 0
    ? r.missing_skills.map(s => `<span class="skill-tag missing">✗ ${escHtml(s)}</span>`).join('')
    : '<span style="color:var(--success);font-size:0.875rem">🎉 All required skills matched!</span>'

  // Extracted
  const extractedEl = document.getElementById('result-extracted')!
  document.getElementById('extracted-count')!.textContent = String(r.all_extracted_skills.length)
  extractedEl.innerHTML = r.all_extracted_skills.length > 0
    ? r.all_extracted_skills.map(s => `<span class="skill-tag extracted">${escHtml(s)}</span>`).join('')
    : '<span style="color:var(--text-muted);font-size:0.875rem">No skills extracted</span>'

  // Progress
  document.getElementById('result-progress')!.innerHTML = `
    <div class="progress-wrap">
      <div class="progress-header">
        <span class="progress-label">Skill Match</span>
        <span class="progress-value ${scoreCls}">${r.match_percentage.toFixed(1)}%</span>
      </div>
      <div class="progress-bar-track">
        <div class="progress-bar-fill" id="prog-bar" style="width:0%"></div>
      </div>
    </div>
    <div style="display:flex;gap:1.5rem;font-size:0.8125rem;color:var(--text-secondary);margin-top:0.75rem">
      <span>✅ Matched: <strong style="color:var(--text-primary)">${r.matched_skills.length}</strong></span>
      <span>❌ Missing: <strong style="color:var(--text-primary)">${r.missing_skills.length}</strong></span>
      <span>🔍 Found: <strong style="color:var(--text-primary)">${r.all_extracted_skills.length}</strong></span>
    </div>
  `
  setTimeout(() => {
    const bar = document.getElementById('prog-bar')
    if (bar) bar.style.width = `${Math.min(100, r.match_percentage)}%`
  }, 100)

  // Recommendations
  const recEl = document.getElementById('result-recommendations')!
  document.getElementById('rec-count')!.textContent = String(r.recommendations.length)
  if (r.recommendations.length === 0) {
    recEl.innerHTML = `<div class="empty-state" style="padding:2rem">
      <span class="empty-icon" style="font-size:2.5rem">🎯</span>
      <p class="empty-title">No recommendations needed</p>
      <p class="empty-text">You already have all the required skills!</p>
    </div>`
  } else {
    recEl.innerHTML = `<div class="rec-list">${r.recommendations.map(rec => `
      <div class="rec-card">
        <div class="rec-header">
          <span class="rec-skill">${escHtml(rec.skill)}</span>
          <span class="priority-badge ${rec.priority.toLowerCase()}">${escHtml(rec.priority)}</span>
        </div>
        <p class="rec-reason">${escHtml(rec.reason)}</p>
        <div class="rec-topics">
          ${rec.recommended_topics.map(t => `<span class="rec-topic">${escHtml(t)}</span>`).join('')}
        </div>
      </div>
    `).join('')}</div>`
  }
}

// ===== DASHBOARD =====
async function initDashboard() {
  if (!currentUser) return

  document.getElementById('dash-greeting')!.textContent = `Welcome back, ${currentUser.name.split(' ')[0]}! 👋`

  try {
    const history: AnalysisResult[] = await fetchHistory()

    // Stats — use required_match_percentage for custom_jd, match_percentage otherwise
    const total = history.length
    const getScore = (r: AnalysisResult) =>
      r.analysis_mode === 'custom_jd' && r.required_match_percentage != null
        ? r.required_match_percentage
        : r.match_percentage
    const avg = total > 0 ? history.reduce((s, r) => s + getScore(r), 0) / total : 0
    const best = total > 0 ? Math.max(...history.map(r => getScore(r))) : 0

    // Unique skills across all analyses
    const allSkillsSet = new Set<string>()
    history.forEach(r => r.all_extracted_skills.forEach(s => allSkillsSet.add(s)))

    document.getElementById('stat-total')!.textContent = String(total)
    document.getElementById('stat-avg')!.textContent = avg > 0 ? `${avg.toFixed(1)}%` : '—'
    document.getElementById('stat-best')!.textContent = best > 0 ? `${best.toFixed(1)}%` : '—'
    document.getElementById('stat-skills')!.textContent = String(allSkillsSet.size)

    // Top extracted skills
    const skillFreq: Record<string, number> = {}
    history.forEach(r => r.all_extracted_skills.forEach(s => { skillFreq[s] = (skillFreq[s] || 0) + 1 }))
    const topExtracted = Object.entries(skillFreq).sort((a, b) => b[1] - a[1]).slice(0, 6)
    const maxExt = topExtracted[0]?.[1] || 1

    document.getElementById('dash-top-skills')!.innerHTML = topExtracted.length > 0
      ? `<div class="skill-rank-list">${topExtracted.map(([name, count]) => `
          <div class="skill-rank-item">
            <span class="skill-rank-name">${escHtml(name)}</span>
            <div class="skill-rank-bar-track">
              <div class="skill-rank-bar-fill" style="width:${(count/maxExt*100).toFixed(0)}%;background:linear-gradient(90deg,var(--accent),var(--primary))"></div>
            </div>
            <span class="skill-rank-count">${count}</span>
          </div>
        `).join('')}</div>`
      : '<p style="color:var(--text-muted);font-size:0.875rem">No data yet. Run your first analysis!</p>'

    // Top missing skills
    const missingFreq: Record<string, number> = {}
    history.forEach(r => r.missing_skills.forEach(s => { missingFreq[s] = (missingFreq[s] || 0) + 1 }))
    const topMissing = Object.entries(missingFreq).sort((a, b) => b[1] - a[1]).slice(0, 6)
    const maxMiss = topMissing[0]?.[1] || 1

    document.getElementById('dash-missing-skills')!.innerHTML = topMissing.length > 0
      ? `<div class="skill-rank-list">${topMissing.map(([name, count]) => `
          <div class="skill-rank-item">
            <span class="skill-rank-name">${escHtml(name)}</span>
            <div class="skill-rank-bar-track">
              <div class="skill-rank-bar-fill" style="width:${(count/maxMiss*100).toFixed(0)}%;background:linear-gradient(90deg,var(--danger),var(--warning))"></div>
            </div>
            <span class="skill-rank-count">${count}</span>
          </div>
        `).join('')}</div>`
      : '<p style="color:var(--text-muted);font-size:0.875rem">Great! No common skill gaps found.</p>'

    // Recent analyses
    const recent = history.slice(0, 5)
    document.getElementById('dash-recent')!.innerHTML = recent.length > 0
      ? renderHistoryList(recent)
      : `<div class="empty-state" style="padding:2rem">
           <span class="empty-icon" style="font-size:2.5rem">🔬</span>
           <p class="empty-title">No analyses yet</p>
           <p class="empty-text">Upload your first resume to get started</p>
         </div>`

  } catch (err: any) {
    showToast('Failed to load dashboard data', 'error')
  }
}

// ===== HISTORY PAGE =====
async function initHistoryPage() {
  const listEl = document.getElementById('history-list')!
  listEl.innerHTML = '<div style="color:var(--text-muted);font-size:0.875rem;padding:2rem;text-align:center">Loading history...</div>'

  try {
    const history: AnalysisResult[] = await fetchHistory()
    if (history.length === 0) {
      listEl.innerHTML = `<div class="empty-state">
        <span class="empty-icon">📋</span>
        <p class="empty-title">No analysis history yet</p>
        <p class="empty-text">Analyze your first resume to see results here</p>
        <button class="btn btn-primary" onclick="window.sbNav('analyze')">🚀 Analyze Resume</button>
      </div>`
    } else {
      listEl.innerHTML = renderHistoryList(history)
    }
  } catch {
    listEl.innerHTML = '<div class="alert error" style="margin:0">Failed to load history.</div>'
  }
}

function renderHistoryList(history: AnalysisResult[]) {
  return `<div class="history-list">${history.map(r => {
    const isJD    = r.analysis_mode === 'custom_jd'
    // Use required_match_percentage for custom JD (the meaningful primary score),
    // match_percentage for job-role analyses.
    const score   = isJD && r.required_match_percentage != null
      ? r.required_match_percentage
      : r.match_percentage
    const ratingCls = getRatingClass(r.rating)
    const scoreCls  = getScoreClass(score)
    const modeBadge = isJD
      ? `<span style="font-size:0.7rem;padding:0.15rem 0.5rem;border-radius:var(--radius-full);background:rgba(0,212,170,0.15);color:var(--accent);font-weight:600;margin-left:0.5rem">Custom JD</span>`
      : `<span style="font-size:0.7rem;padding:0.15rem 0.5rem;border-radius:var(--radius-full);background:rgba(108,99,255,0.15);color:var(--primary-light);font-weight:600;margin-left:0.5rem">Job Role</span>`
    const companyNote = isJD && r.jd_company ? ` · ${escHtml(r.jd_company)}` : ''
    return `
    <div class="history-item" onclick="window.sbViewResult(${r.id})">
      <div>
        <div class="history-role">${escHtml(r.target_role)}${companyNote}${modeBadge}</div>
        <div class="history-filename">📎 ${escHtml(r.filename)}</div>
        <div class="history-date">🕐 ${formatDate(r.created_at)}</div>
      </div>
      <div class="history-meta">
        <div class="history-score ${scoreCls}">${score.toFixed(1)}%</div>
        <span class="rating-badge ${ratingCls}">${escHtml(r.rating)}</span>
      </div>
    </div>
  `}).join('')}</div>`
}

async function viewResultById(id: number) {
  const overlay = document.getElementById('loading-overlay')!
  const loadingText = document.getElementById('loading-text')!
  overlay.style.display = 'flex'
  loadingText.textContent = 'Loading analysis...'
  try {
    const result = await fetchAnalysis(id)
    overlay.style.display = 'none'

    if (result.analysis_mode === 'custom_jd') {
      // Route custom JD history entries to the JD result page.
      // Convert the AnalysisResult (unified schema) into the shape renderJDResult expects.
      currentJDResult = {
        id: result.id,
        user_id: result.user_id,
        filename: result.filename,
        file_size: result.file_size,
        analysis_mode: 'custom_jd',
        job_title: result.target_role,
        company_name: result.jd_company,
        jd_required_skills: result.jd_required_skills ?? [],
        jd_preferred_skills: result.jd_preferred_skills ?? [],
        jd_all_skills: result.jd_required_skills ?? [],
        resume_skills: result.all_extracted_skills,
        matched_required: result.matched_required ?? result.matched_skills,
        missing_required: result.missing_required ?? result.missing_skills,
        matched_preferred: [],
        missing_preferred: [],
        required_match_percentage: result.required_match_percentage ?? result.match_percentage,
        preferred_match_percentage: undefined,
        rating: result.rating,
        experience_requirements: [],
        recommendations: result.recommendations,
        message: result.message,
        created_at: result.created_at,
      } as CustomJDResult
      showPage('jd-result')
      renderJDResult(currentJDResult)
    } else {
      currentResult = result
      showPage('result')
      renderResult(result)
    }
  } catch (err: any) {
    overlay.style.display = 'none'
    showToast(err.message, 'error')
  }
}

// ===== INIT =====
async function init() {
  render()

  if (currentToken) {
    const ok = await fetchMe()
    if (ok) {
      updateNavbar()
      showPage('dashboard')
      return
    }
  }

  showPage('landing')
}

init()
