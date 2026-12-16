import axios from 'axios'

export function getApiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
      return 'A solicitação demorou mais que o esperado. Verifique sua conexão e tente novamente.'
    }

    if (!error.response) {
      return 'Não foi possível conectar ao servidor. Verifique sua conexão e tente novamente.'
    }
  }

  return 'Não foi possível concluir a solicitação. Tente novamente.'
}

export const useApi = () => {
  const config = useRuntimeConfig()

  const api = axios.create({
    baseURL: config.public.apiBase,
    timeout: 15_000,
  })

  api.interceptors.request.use((request) => {
    if (import.meta.client) {
      const token = window.sessionStorage.getItem('smart-finance-token')

      if (token) {
        request.headers.Authorization = `Token ${token}`
      }
    }

    return request
  })

  return api
}
