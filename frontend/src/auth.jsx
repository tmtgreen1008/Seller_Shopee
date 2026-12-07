import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, login as apiLogin, setUnauthorizedHandler } from './api'

const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)

export function AuthProvider({ children }) {
  const [me, setMe] = useState(null)
  const [loading, setLoading] = useState(!!localStorage.getItem('token'))

  const logout = useCallback(() => {
    localStorage.removeItem('token')
    setMe(null)
  }, [])

  const refresh = useCallback(async () => {
    const data = await api('/me')
    setMe(data)
    return data
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(logout)
    if (localStorage.getItem('token')) {
      refresh().catch(logout).finally(() => setLoading(false))
    }
  }, [logout, refresh])

  const signIn = async (email, password) => {
    const d = await apiLogin(email, password)
    localStorage.setItem('token', d.access_token)
    return refresh()
  }

  const signUp = async (email, password) => {
    await api('/auth/register', { method: 'POST', body: { email, password } })
    return signIn(email, password)
  }

  return <Ctx.Provider value={{ me, loading, signIn, signUp, logout, refresh }}>{children}</Ctx.Provider>
}
