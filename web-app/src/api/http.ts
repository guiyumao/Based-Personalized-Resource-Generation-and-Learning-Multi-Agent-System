import axios from 'axios'
import { useAuthStore } from '../stores/auth'
import { beginGenerationRequest, endGenerationRequest } from '../stores/generationRequests'

type ServiceKey = 'user' | 'agent' | 'resource' | 'evaluation' | 'teacher' | 'system'

function readRequiredEnv(name: string) {
  const value = import.meta.env[name]
  if (!value) {
    throw new Error(`Missing required frontend environment variable: ${name}`)
  }
  return value
}

// The SakuraFrp build uses one origin. The explicit mode flag takes precedence
// over .env.local, which Vite otherwise loads for production builds as well.
const sameOrigin = import.meta.env.VITE_SAKURAFRP_SAME_ORIGIN === 'true'
export const serviceEndpoints: Record<ServiceKey, string> = sameOrigin ? {
  user: '/api/user',
  agent: '/api/agent',
  resource: '/api/resource',
  evaluation: '/api/evaluation',
  teacher: '/api/teacher',
  system: '/api/system',
} : {
  user: readRequiredEnv('VITE_USER_API_BASE_URL'),
  agent: readRequiredEnv('VITE_AGENT_API_BASE_URL'),
  resource: readRequiredEnv('VITE_RESOURCE_API_BASE_URL'),
  evaluation: readRequiredEnv('VITE_EVALUATION_API_BASE_URL'),
  teacher: readRequiredEnv('VITE_TEACHER_API_BASE_URL'),
  system: readRequiredEnv('VITE_SYSTEM_API_BASE_URL'),
}

function createHttpClient(baseURL: string) {
  const client = axios.create({
    baseURL,
    timeout: 120000,  // 2 min — DeepSeek LLM can take 30-60s per request
  })
  client.interceptors.request.use((config) => {
    if (config.method?.toLowerCase() === 'post') {
      const key = beginGenerationRequest(useAuthStore().user?.userId ?? 0, config.url || '', config.data)
      ;(config as typeof config & { generationKey?: string }).generationKey = key
    }
    return config
  })

  client.interceptors.request.use((config) => {
    const token = useAuthStore().token
    if (token) config.headers.Authorization = `Bearer ${token}`
    return config
  })

  client.interceptors.response.use(
    (response) => {
      endGenerationRequest((response.config as typeof response.config & { generationKey?: string }).generationKey)
      if (response.config.method?.toLowerCase() === 'post') window.dispatchEvent(new Event('generation-tasks-changed'))
      return response
    },
    async (error) => {
      endGenerationRequest(error?.config?.generationKey)
      const status = error?.response?.status
      const requestUrl = String(error?.config?.url ?? '')
      const isAuthRequest = requestUrl.includes('/login') || requestUrl.includes('/register')
      // Third-party academic-system credentials are unrelated to the platform
      // session: a rejection there must never sign the learner out.
      const isCredentialRequest = requestUrl.includes('/jw/')
      const config = error?.config
      const retryConfig = config as (typeof config & { __retried?: boolean }) | undefined
      const method = String(config?.method ?? '').toLowerCase()
      const isTimeout = error?.code === 'ECONNABORTED'
      // A restarting local service or a short 5xx window must not leave the
      // page stuck on "加载失败" until the learner manually retries. Retry one
      // idempotent GET; never retry a timeout (it would double the wait) or a
      // write request (it may already have been applied server-side).
      if (
        retryConfig &&
        method === 'get' &&
        !isAuthRequest &&
        !isTimeout &&
        !retryConfig.__retried &&
        (!error.response || (typeof status === 'number' && status >= 500))
      ) {
        retryConfig.__retried = true
        await new Promise((resolve) => setTimeout(resolve, 400))
        return client.request(retryConfig)
      }
      if (status === 401 && !isAuthRequest && !isCredentialRequest && typeof window !== 'undefined') {
        const auth = useAuthStore()
        // A request from the previous login can finish after account switching.
        // Its failure must not log out the new account.
        if (error?.config?.headers?.Authorization !== `Bearer ${auth.token}`)
          return Promise.reject(error)
        auth.clear()
        if (window.location.pathname !== '/login') {
          window.location.assign('/login?reason=session-expired')
        }
      }
      return Promise.reject(error)
    },
  )

  return client
}

export const userApi = createHttpClient(serviceEndpoints.user)
export const agentApi = createHttpClient(serviceEndpoints.agent)
export const qaApi = createHttpClient(serviceEndpoints.agent)
export const contentApi = createHttpClient(serviceEndpoints.agent)
export const evaluationApi = createHttpClient(serviceEndpoints.evaluation)
export const teacherApi = createHttpClient(serviceEndpoints.teacher)
export const systemApi = createHttpClient(serviceEndpoints.system)
export const resourceApi = createHttpClient(serviceEndpoints.resource)
