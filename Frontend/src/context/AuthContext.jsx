import { useCallback, useMemo, useState } from 'react'
import AuthContext from './authContext.js'
const KEY = 'enstyra-demo-user'

function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem(KEY) || 'null')
  } catch {
    return null
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(getStoredUser)
  const signIn = useCallback((email, name) => {
    const next = { email, name: name || email.split('@')[0] }
    localStorage.setItem(KEY, JSON.stringify(next))
    setUser(next)
  }, [])
  const signOut = useCallback(() => {
    localStorage.removeItem(KEY)
    setUser(null)
  }, [])
  const updateName = useCallback((name) => {
    if (!user || !name.trim()) return
    const updatedUser = { ...user, name: name.trim() }
    localStorage.setItem(KEY, JSON.stringify(updatedUser))
    setUser(updatedUser)
  }, [user])
  const value = useMemo(() => ({ user, signIn, signOut, updateName }), [user, signIn, signOut, updateName])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
