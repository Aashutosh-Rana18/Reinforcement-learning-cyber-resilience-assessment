export async function request(path, { token, method = 'GET', body } = {}) {
  const headers = { Accept: 'application/json' }
  if (token) headers.Authorization = 'Bearer ' + token
  if (body) headers['Content-Type'] = 'application/json'
  let response
  try {
    response = await fetch(path, {
      method, headers, body: JSON.stringify(body), signal: AbortSignal.timeout(6000)
    })
  } catch {
    throw new Error('Cannot reach the local API. Check the service and try again.')
  }
  if (token && response.status === 401 && token === sessionStorage.getItem('token')) {
    sessionStorage.removeItem('token')
    location.replace('/login')
  }
  const data = await response.json()
  if (!response.ok) throw new Error(data.error || 'Request failed')
  return data
}
