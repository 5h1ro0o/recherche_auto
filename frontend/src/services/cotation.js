/**
 * Service API pour la cotation automobile
 */

import axios from 'axios'

const API = axios.create({ baseURL: '/api/cotation' })

/**
 * Estime le prix actuel d'un véhicule
 */
export async function estimatePrice(params) {
  const { data } = await API.post('/estimate', params)
  return data
}

/**
 * Prédit la courbe de prix passée et future
 */
export async function getTimeline(params) {
  const { data } = await API.post('/timeline', params)
  return data
}

/**
 * Calcule la courbe de dépréciation
 */
export async function getDepreciation(params) {
  const { data } = await API.post('/depreciation', params)
  return data
}

/**
 * Compare la dépréciation de plusieurs véhicules
 */
export async function compareVehicles(params) {
  const { data } = await API.post('/compare', params)
  return data
}

/**
 * Analyse achat/vente optimale
 */
export async function getOptimalPurchase(params) {
  const { data } = await API.post('/optimal', params)
  return data
}

/**
 * Récupère les marques disponibles
 */
export async function getBrands() {
  const { data } = await API.get('/brands')
  return data.brands
}

/**
 * Récupère les modèles pour une marque
 */
export async function getModels(brand) {
  const { data } = await API.get(`/models/${encodeURIComponent(brand)}`)
  return data.models
}

/**
 * Récupère les métriques du modèle ML
 */
export async function getMetrics() {
  const { data } = await API.get('/metrics')
  return data
}
