import React, { useState, useEffect, useCallback } from 'react'
import {
  Chart as ChartJS,
  CategoryScale, LinearScale, PointElement, LineElement,
  Filler, Tooltip, Legend, Title
} from 'chart.js'
import { Line } from 'react-chartjs-2'
import * as cotationAPI from '../services/cotation'

ChartJS.register(
  CategoryScale, LinearScale, PointElement, LineElement,
  Filler, Tooltip, Legend, Title
)

export default function CotationPage() {
  // Form state
  const [brands, setBrands] = useState([])
  const [models, setModels] = useState([])
  const [form, setForm] = useState({
    brand: '', model: '', year: 2020, mileage: 50000,
    fuel_type: 'Essence', transmission: 'Manuelle',
  })

  // Results state
  const [estimate, setEstimate] = useState(null)
  const [timeline, setTimeline] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [activeTab, setActiveTab] = useState('estimate')

  // Charger les marques au montage
  useEffect(() => {
    cotationAPI.getBrands().then(setBrands).catch(console.error)
  }, [])

  // Charger les modèles quand la marque change
  useEffect(() => {
    if (form.brand) {
      cotationAPI.getModels(form.brand).then(setModels).catch(() => setModels([]))
    } else {
      setModels([])
    }
  }, [form.brand])

  const updateForm = (field, value) => {
    setForm(prev => ({ ...prev, [field]: value }))
    if (field === 'brand') setForm(prev => ({ ...prev, brand: value, model: '' }))
  }

  // Lancer l'estimation
  const handleEstimate = useCallback(async () => {
    if (!form.brand || !form.model) {
      setError('Veuillez sélectionner une marque et un modèle')
      return
    }
    setLoading(true)
    setError(null)
    try {
      const [est, tl] = await Promise.all([
        cotationAPI.estimatePrice(form),
        cotationAPI.getTimeline({ ...form, years_future: 5 })
      ])
      setEstimate(est)
      setTimeline(tl)
    } catch (err) {
      setError(err.response?.data?.detail || "Erreur lors de l'estimation")
    } finally {
      setLoading(false)
    }
  }, [form])

  // Chart: Courbe temporelle (passé + futur)
  const timelineChartData = timeline ? {
    labels: [
      ...timeline.past_prices.map(p => p.year),
      ...timeline.future_prices.map(p => p.year),
    ],
    datasets: [
      {
        label: 'Cote estimée (€)',
        data: [
          ...timeline.past_prices.map(p => p.price),
          ...timeline.future_prices.map(p => p.price),
        ],
        borderColor: '#3b82f6',
        backgroundColor: 'rgba(59,130,246,0.1)',
        fill: false,
        tension: 0.3,
        pointRadius: 4,
        pointBackgroundColor: (ctx) => {
          const i = ctx.dataIndex
          return i < timeline.past_prices.length ? '#3b82f6' : '#f59e0b'
        },
        borderDash: (ctx) => [], // sera géré par segment
        segment: {
          borderDash: (ctx) =>
            ctx.p0DataIndex >= timeline.past_prices.length - 1 ? [6, 3] : [],
          borderColor: (ctx) =>
            ctx.p0DataIndex >= timeline.past_prices.length - 1
              ? '#f59e0b' : '#3b82f6',
        },
      },
      {
        label: 'Fourchette haute',
        data: [
          ...timeline.past_prices.map(p => p.price_high),
          ...timeline.future_prices.map(p => p.price_high),
        ],
        borderColor: 'rgba(34,197,94,0.3)',
        backgroundColor: 'rgba(34,197,94,0.05)',
        fill: false,
        tension: 0.3,
        pointRadius: 0,
        borderDash: [4, 4],
      },
      {
        label: 'Fourchette basse',
        data: [
          ...timeline.past_prices.map(p => p.price_low),
          ...timeline.future_prices.map(p => p.price_low),
        ],
        borderColor: 'rgba(239,68,68,0.3)',
        backgroundColor: 'rgba(239,68,68,0.05)',
        fill: '-1',
        tension: 0.3,
        pointRadius: 0,
        borderDash: [4, 4],
      },
    ]
  } : null

  const timelineChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      title: {
        display: true,
        text: 'Évolution de la cote dans le temps',
        font: { size: 16, weight: 'bold' },
        color: '#1e293b'
      },
      legend: {
        position: 'bottom',
        labels: { usePointStyle: true, padding: 15 }
      },
      tooltip: {
        callbacks: {
          label: (ctx) => `${ctx.dataset.label}: ${ctx.parsed.y.toLocaleString('fr-FR')} €`
        }
      }
    },
    scales: {
      x: {
        title: { display: true, text: 'Année', font: { weight: 'bold' } },
        grid: { display: false }
      },
      y: {
        title: { display: true, text: 'Prix (€)', font: { weight: 'bold' } },
        ticks: {
          callback: v => `${(v / 1000).toFixed(0)}k €`
        }
      }
    },
    interaction: { intersect: false, mode: 'index' }
  }

  // Chart: Dépréciation en %
  const depreciationChartData = timeline ? {
    labels: timeline.past_prices.map(p => `${p.age} an${p.age > 1 ? 's' : ''}`),
    datasets: [{
      label: 'Dépréciation (%)',
      data: timeline.past_prices.map(p =>
        ((1 - p.price / timeline.price_new) * 100).toFixed(1)
      ),
      borderColor: '#ef4444',
      backgroundColor: 'rgba(239,68,68,0.1)',
      fill: true,
      tension: 0.3,
      pointRadius: 5,
      pointBackgroundColor: '#ef4444',
    }]
  } : null

  const depreciationChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      title: {
        display: true,
        text: 'Taux de dépréciation cumulé',
        font: { size: 16, weight: 'bold' },
        color: '#1e293b'
      },
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: (ctx) => `Perte: ${ctx.parsed.y}% de la valeur neuve`
        }
      }
    },
    scales: {
      x: {
        title: { display: true, text: 'Âge du véhicule', font: { weight: 'bold' } },
        grid: { display: false }
      },
      y: {
        title: { display: true, text: 'Dépréciation (%)', font: { weight: 'bold' } },
        min: 0, max: 100,
        ticks: { callback: v => `${v}%` }
      }
    }
  }

  return (
    <div className="cotation-page">
      <div className="cotation-header">
        <h1>Cotation Automobile</h1>
        <p>Estimez la valeur de votre véhicule avec notre modèle prédictif IA</p>
      </div>

      {/* FORMULAIRE */}
      <div className="cotation-form-card">
        <h2>Caractéristiques du véhicule</h2>
        <div className="cotation-form-grid">
          <div className="form-group">
            <label>Marque</label>
            <select value={form.brand} onChange={e => updateForm('brand', e.target.value)}>
              <option value="">-- Sélectionner --</option>
              {brands.map(b => <option key={b} value={b}>{b}</option>)}
            </select>
          </div>
          <div className="form-group">
            <label>Modèle</label>
            <select value={form.model} onChange={e => updateForm('model', e.target.value)} disabled={!form.brand}>
              <option value="">-- Sélectionner --</option>
              {models.map(m => <option key={m} value={m}>{m}</option>)}
            </select>
          </div>
          <div className="form-group">
            <label>Année</label>
            <input type="number" min="1990" max="2027" value={form.year}
              onChange={e => updateForm('year', parseInt(e.target.value) || 2020)} />
          </div>
          <div className="form-group">
            <label>Kilométrage</label>
            <input type="number" min="0" step="1000" value={form.mileage}
              onChange={e => updateForm('mileage', parseInt(e.target.value) || 0)} />
          </div>
          <div className="form-group">
            <label>Carburant</label>
            <select value={form.fuel_type} onChange={e => updateForm('fuel_type', e.target.value)}>
              {['Essence', 'Diesel', 'Hybride', 'Électrique', 'Hybride rechargeable', 'GPL'].map(f =>
                <option key={f} value={f}>{f}</option>
              )}
            </select>
          </div>
          <div className="form-group">
            <label>Boîte de vitesses</label>
            <select value={form.transmission} onChange={e => updateForm('transmission', e.target.value)}>
              {['Manuelle', 'Automatique', 'Robotisée', 'CVT'].map(t =>
                <option key={t} value={t}>{t}</option>
              )}
            </select>
          </div>
        </div>
        <button className="cotation-submit-btn" onClick={handleEstimate} disabled={loading}>
          {loading ? 'Estimation en cours...' : 'Estimer la cote'}
        </button>
        {error && <div className="cotation-error">{error}</div>}
      </div>

      {/* RÉSULTATS */}
      {estimate && (
        <>
          {/* PRIX ESTIMÉ */}
          <div className="cotation-result-card">
            <div className="result-main">
              <div className="result-price-block">
                <span className="result-label">Cote estimée</span>
                <span className="result-price">{estimate.price_estimated.toLocaleString('fr-FR')} €</span>
                <span className="result-range">
                  {estimate.price_low.toLocaleString('fr-FR')} € — {estimate.price_high.toLocaleString('fr-FR')} €
                </span>
              </div>
              <div className="result-stats">
                <div className="stat-item">
                  <span className="stat-label">Prix neuf</span>
                  <span className="stat-value">{estimate.price_new.toLocaleString('fr-FR')} €</span>
                </div>
                <div className="stat-item">
                  <span className="stat-label">Dépréciation</span>
                  <span className="stat-value loss">-{estimate.depreciation_pct}%</span>
                </div>
                <div className="stat-item">
                  <span className="stat-label">Confiance du modèle</span>
                  <span className="stat-value">{estimate.confidence}%</span>
                </div>
                <div className="stat-item">
                  <span className="stat-label">Segment</span>
                  <span className="stat-value">{estimate.details?.segment}</span>
                </div>
              </div>
            </div>
          </div>

          {/* ONGLETS GRAPHIQUES */}
          <div className="cotation-tabs">
            <button className={activeTab === 'estimate' ? 'active' : ''} onClick={() => setActiveTab('estimate')}>
              Évolution de la cote
            </button>
            <button className={activeTab === 'depreciation' ? 'active' : ''} onClick={() => setActiveTab('depreciation')}>
              Courbe de dépréciation
            </button>
          </div>

          {/* GRAPHIQUE PRINCIPAL */}
          <div className="cotation-chart-card">
            {activeTab === 'estimate' && timelineChartData && (
              <div className="chart-container">
                <Line data={timelineChartData} options={timelineChartOptions} />
                <div className="chart-legend-info">
                  <span className="legend-past">Ligne continue = cote passée</span>
                  <span className="legend-future">Ligne pointillée = prédiction future</span>
                  <span className="legend-range">Zone grisée = intervalle de confiance</span>
                </div>
              </div>
            )}
            {activeTab === 'depreciation' && depreciationChartData && (
              <div className="chart-container">
                <Line data={depreciationChartData} options={depreciationChartOptions} />
              </div>
            )}
          </div>

          {/* TABLEAU DÉTAILLÉ */}
          {timeline && (
            <div className="cotation-table-card">
              <h3>Détail année par année</h3>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Année</th>
                      <th>Âge</th>
                      <th>Km estimés</th>
                      <th>Cote estimée</th>
                      <th>Fourchette</th>
                      <th>Type</th>
                    </tr>
                  </thead>
                  <tbody>
                    {timeline.past_prices.map((p, i) => (
                      <tr key={`past-${i}`} className={p.year === new Date().getFullYear() ? 'current-year' : ''}>
                        <td>{p.year}</td>
                        <td>{p.age} an{p.age > 1 ? 's' : ''}</td>
                        <td>{p.mileage.toLocaleString('fr-FR')} km</td>
                        <td className="price-cell">{p.price.toLocaleString('fr-FR')} €</td>
                        <td className="range-cell">
                          {p.price_low.toLocaleString('fr-FR')} - {p.price_high.toLocaleString('fr-FR')} €
                        </td>
                        <td><span className="badge past">Passé</span></td>
                      </tr>
                    ))}
                    {timeline.future_prices.map((p, i) => (
                      <tr key={`future-${i}`} className="future-row">
                        <td>{p.year}</td>
                        <td>{p.age} an{p.age > 1 ? 's' : ''}</td>
                        <td>{p.mileage.toLocaleString('fr-FR')} km</td>
                        <td className="price-cell">{p.price.toLocaleString('fr-FR')} €</td>
                        <td className="range-cell">
                          {p.price_low.toLocaleString('fr-FR')} - {p.price_high.toLocaleString('fr-FR')} €
                        </td>
                        <td><span className="badge future">Prédiction</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* MÉTRIQUES DU MODÈLE */}
          {estimate.model_metrics && estimate.model_metrics.r2 > 0 && (
            <div className="cotation-metrics-card">
              <h3>Performance du modèle prédictif</h3>
              <div className="metrics-grid">
                <div className="metric">
                  <span className="metric-label">Erreur moyenne (MAE)</span>
                  <span className="metric-value">{Math.round(estimate.model_metrics.mae).toLocaleString('fr-FR')} €</span>
                </div>
                <div className="metric">
                  <span className="metric-label">Erreur relative (MAPE)</span>
                  <span className="metric-value">{estimate.model_metrics.mape.toFixed(1)}%</span>
                </div>
                <div className="metric">
                  <span className="metric-label">Score R²</span>
                  <span className="metric-value">{(estimate.model_metrics.r2 * 100).toFixed(1)}%</span>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
