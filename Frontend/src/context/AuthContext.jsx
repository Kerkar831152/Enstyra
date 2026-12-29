import { useCallback, useEffect, useMemo, useState } from 'react'
import AuthContext from './authContext.js'
import api, { TOKEN_KEY } from '../services/api.js'

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  // Restore an existing login when the page reloads.
  useEffect(() => {
    async function restoreSession() {
      const token = localStorage.getItem(TOKEN_KEY)

      if (!token) {
        setLoading(false)
        return
      }

      try {
        const response = await api.get('/users/me')
        setUser(response.data)
      } catch {
        localStorage.removeItem(TOKEN_KEY)
        setUser(null)
      } finally {
        setLoading(false)
      }
    }

    restoreSession()
  }, [])

  const signIn = useCallback(async (email, password) => {
    const loginResponse = await api.post('/users/login', {
      email,
      password,
    })

    const token = loginResponse.data.access_token

    if (!token) {
      throw new Error('The server did not return an access token.')
    }

    localStorage.setItem(TOKEN_KEY, token)

    try {
      const profileResponse = await api.get('/users/me')
      setUser(profileResponse.data)
      return profileResponse.data
    } catch (error) {
      localStorage.removeItem(TOKEN_KEY)
      setUser(null)
      throw error
    }
  }, [])

  const register = useCallback(async (name, email, password, gender) => {
    await api.post('/users/register', {
      name,
      email,
      password,
      gender: gender || null,
    })

    // Automatically log in after successful registration.
    return signIn(email, password)
  }, [signIn])

  const signOut = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    setUser(null)
  }, [])

  const updateName = useCallback((name) => {
    if (!name.trim()) return

    setUser((current) => {
      if (!current) return current
      return { ...current, name: name.trim() }
    })
  }, [])

  const updateProfile = useCallback(async (profile) => {
    const response = await api.patch('/users/me', profile)
    setUser(response.data)
    return response.data
  }, [])

  const value = useMemo(() => ({
    user,
    loading,
    signIn,
    register,
    signOut,
    updateName,
    updateProfile,
  }), [user, loading, signIn, register, signOut, updateName, updateProfile])

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}