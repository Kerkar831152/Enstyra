import { useState } from 'react'
import { ArrowLeft, ArrowRight, Check, Eye, EyeOff, Mail } from 'lucide-react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import Brand from '../components/common/Brand.jsx'
import useAuth from '../hooks/useAuth.js'

const validEmail = (email) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)

function getErrorMessage(error) {
  const detail = error.response?.data?.detail

  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((item) => item.msg).join(', ')

  return error.message || 'Something went wrong. Please try again.'
}

function AuthLayout({ title, description, children }) {
  return (
    <main className="auth-page">
      <section className="auth-form-side">
        <Brand />
        <Link className="back-home" to="/">
          <ArrowLeft size={14} /> Back to home
        </Link>

        <div className="auth-content">
          <p className="eyebrow">A WARDROBE THAT FEELS LIKE YOU</p>
          <h1>{title}</h1>
          <p className="auth-description">{description}</p>
          {children}
        </div>

        <small>© 2025 ENSTYRA</small>
      </section>

      <aside className="auth-image">
        <img
          src="https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=1200&q=85"
          alt="Everyday outfit inspiration"
        />
        <div>
          <span>STYLE, WITH INTENTION.</span>
          <p>“A little more perspective can make a lot more of what you already have.”</p>
        </div>
      </aside>
    </main>
  )
}

function PasswordInput({ password, setPassword, label = 'Password' }) {
  const [visible, setVisible] = useState(false)

  return (
    <label className="form-field">
      <span>{label}</span>
      <div className="password-input">
        <input
          type={visible ? 'text' : 'password'}
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          minLength={8}
          required
          autoComplete={label === 'Password' ? 'current-password' : 'new-password'}
        />
        <button
          type="button"
          onClick={() => setVisible(!visible)}
          aria-label={visible ? 'Hide password' : 'Show password'}
        >
          {visible ? <EyeOff size={16} /> : <Eye size={16} />}
        </button>
      </div>
    </label>
  )
}

export function Login() {
  const { user, signIn } = useAuth()
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (user) return <Navigate to="/dashboard" replace />

  async function submit(event) {
    event.preventDefault()
    setError('')

    if (!validEmail(email)) {
      setError('Enter a valid email address.')
      return
    }

    if (password.length < 8) {
      setError('Use at least 8 characters for your password.')
      return
    }

    setSubmitting(true)

    try {
      await signIn(email.trim(), password)
      navigate('/dashboard')
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Welcome back."
      description="Step into your wardrobe and see what feels right today."
    >
      <form className="auth-form" onSubmit={submit} noValidate>
        <label className="form-field">
          <span>Email address</span>
          <div className="email-input">
            <Mail size={16} />
            <input
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value)
                setError('')
              }}
              required
            />
          </div>
        </label>

        <PasswordInput
          password={password}
          setPassword={(value) => {
            setPassword(value)
            setError('')
          }}
        />

        <div className="form-meta">
          <label><input type="checkbox" /> Keep me signed in</label>
          <Link to="/forgot-password">Forgot password?</Link>
        </div>

        {error && <p className="form-error" role="alert">{error}</p>}

        <button
          className="button button-dark full-button"
          type="submit"
          disabled={submitting}
        >
          {submitting ? 'Logging in...' : 'Log in'}
          <ArrowRight size={15} />
        </button>
      </form>

      <p className="auth-switch">
        New to ENSTYRA? <Link to="/register">Create an account</Link>
      </p>
    </AuthLayout>
  )
}

export function Register() {
  const { user, register } = useAuth()
  const navigate = useNavigate()

  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [gender, setGender] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (user) return <Navigate to="/dashboard" replace />

  async function submit(event) {
    event.preventDefault()
    setError('')

    if (!name.trim()) {
      setError('Please enter your name.')
      return
    }

    if (!validEmail(email)) {
      setError('Enter a valid email address.')
      return
    }

    if (password.length < 8) {
      setError('Choose a password with at least 8 characters.')
      return
    }

    setSubmitting(true)

    try {
      await register(name.trim(), email.trim(), password, gender)
      navigate('/dashboard')
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Make it yours."
      description="Create your account and start seeing your wardrobe differently."
    >
      <form className="auth-form" onSubmit={submit} noValidate>
        <label className="form-field">
          <span>Your name</span>
          <input
            value={name}
            onChange={(event) => {
              setName(event.target.value)
              setError('')
            }}
            placeholder="Alex Morgan"
            required
          />
        </label>

        <label className="form-field">
          <span>Email address</span>
          <div className="email-input">
            <Mail size={16} />
            <input
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value)
                setError('')
              }}
              required
            />
          </div>
        </label>

        <PasswordInput
          label="Choose a password"
          password={password}
          setPassword={(value) => {
            setPassword(value)
            setError('')
          }}
        />

        <label className="form-field">
          <span>Gender (optional)</span>
          <select value={gender} onChange={(event) => setGender(event.target.value)}>
            <option value="">Not specified</option>
            <option value="male">Male</option>
            <option value="female">Female</option>
            <option value="prefer_not_to_say">Prefer not to say</option>
          </select>
        </label>

        {error && <p className="form-error" role="alert">{error}</p>}

        <button
          className="button button-dark full-button"
          type="submit"
          disabled={submitting}
        >
          {submitting ? 'Creating account...' : 'Create account'}
          <ArrowRight size={15} />
        </button>
      </form>

      <p className="auth-switch">
        Already have an account? <Link to="/login">Log in</Link>
      </p>
    </AuthLayout>
  )
}

export function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)

  function submit(event) {
    event.preventDefault()

    if (!validEmail(email)) {
      setError('Enter a valid email address.')
      return
    }

    setError('')
    setSent(true)
  }

  return (
    <AuthLayout
      title={sent ? 'Check your inbox.' : 'A fresh start.'}
      description={
        sent
          ? 'If an account exists for that address, a reset link will arrive shortly.'
          : 'Enter the email address linked to your account.'
      }
    >
      {sent ? (
        <div className="success-panel">
          <span><Check size={17} /></span>
          <p>
            Password reset is not connected yet. No email was sent for {email}.
          </p>
          <Link className="button button-dark full-button" to="/login">
            Return to log in <ArrowRight size={15} />
          </Link>
        </div>
      ) : (
        <form className="auth-form" onSubmit={submit} noValidate>
          <label className="form-field">
            <span>Email address</span>
            <div className="email-input">
              <Mail size={16} />
              <input
                type="email"
                value={email}
                onChange={(event) => {
                  setEmail(event.target.value)
                  setError('')
                }}
                placeholder="you@example.com"
                required
              />
            </div>
          </label>

          {error && <p className="form-error" role="alert">{error}</p>}

          <button className="button button-dark full-button" type="submit">
            Send reset link <ArrowRight size={15} />
          </button>

          <Link className="back-home centered" to="/login">
            <ArrowLeft size={14} /> Back to log in
          </Link>
        </form>
      )}
    </AuthLayout>
  )
}