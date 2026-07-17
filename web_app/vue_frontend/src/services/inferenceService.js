import axios from 'axios'

export const inferenceService = {
  async getModelInfo() {
    const response = await axios.get('/api/model_info', { timeout: 4000 })
    return response.data
  },

  async predict(files = []) {
    const formData = new FormData()
    for (const file of files) formData.append('files', file)

    const response = await axios.post('/api/predict', formData, { timeout: 60000 })
    return response.data
  }
}

export default inferenceService
