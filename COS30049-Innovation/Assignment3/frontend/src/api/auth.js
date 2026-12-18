/**
 * auth.js - API module for signing in and out and for accounts.
 *
 * The session itself is an HttpOnly cookie that the browser keeps and sends; this code never
 * sees it. These functions only send credentials and read back the account.
 */
import { http } from './client.js'

/**
 * Sign in. POST /api/auth/login
 * @param {string} username
 * @param {string} password
 * @returns {Promise<object>} the account
 */
export async function signIn(username, password) {
  const response = await http.post('/auth/login', { username, password })
  return response.data
}

/**
 * Sign out (ends the session on the server). POST /api/auth/logout
 * @returns {Promise<void>}
 */
export async function signOut() {
  await http.post('/auth/logout')
}

/**
 * The signed-in account, or a 401 error when nobody is signed in. GET /api/auth/me
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object>}
 */
export async function getMe({ signal } = {}) {
  const response = await http.get('/auth/me', { signal })
  return response.data
}

/**
 * Change the signed-in user's password. PUT /api/auth/password
 * @param {string} currentPassword
 * @param {string} newPassword
 * @returns {Promise<void>}
 */
export async function changePassword(currentPassword, newPassword) {
  await http.put('/auth/password', { current_password: currentPassword, new_password: newPassword })
}

/**
 * Every account (administrators only). GET /api/users
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object[]>}
 */
export async function listUsers({ signal } = {}) {
  const response = await http.get('/users', { signal })
  return response.data
}

/**
 * Create an account (administrators only). POST /api/users
 * @param {{username: string, display_name: string, password: string, role: string}} account
 * @returns {Promise<object>}
 */
export async function createUser(account) {
  const response = await http.post('/users', account)
  return response.data
}

/**
 * Change an account (administrators only). PUT /api/users/{id}
 * @param {number} id
 * @param {{display_name?: string, role?: string, active?: boolean, password?: string}} changes
 * @returns {Promise<object>}
 */
export async function updateUser(id, changes) {
  const response = await http.put(`/users/${id}`, changes)
  return response.data
}

/**
 * The latest security log entries, newest first (administrators only). GET /api/audit
 * @param {{limit?: number, signal?: AbortSignal}} [options]
 * @returns {Promise<object[]>}
 */
export async function listAudit({ limit = 100, signal } = {}) {
  const response = await http.get('/audit', { params: { limit }, signal })
  return response.data
}
