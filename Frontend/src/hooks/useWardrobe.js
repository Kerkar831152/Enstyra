import { useCallback, useEffect, useState } from 'react'
import api from '../services/api.js'

function mapClothingItem(item) {
  return {
    ...item,
    colour: item.color || 'Unspecified',
    image: item.image_url || null,
    wears: 0,
  }
}

async function fetchWardrobe() {
  const response = await api.get('/clothing')
  return response.data.map(mapClothingItem)
}

export default function useWardrobe() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // Initial fetch: update state after the API responds.
  useEffect(() => {
    let active = true

    fetchWardrobe()
      .then((wardrobe) => {
        if (!active) return
        setItems(wardrobe)
        setError('')
      })
      .catch((err) => {
        if (!active) return

        const message = err.response?.data?.detail
        setError(
          typeof message === 'string'
            ? message
            : 'Could not load your wardrobe.'
        )
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  // Manual refresh after uploading or changing clothing.
  const refresh = useCallback(async () => {
    setLoading(true)

    try {
      const wardrobe = await fetchWardrobe()
      setItems(wardrobe)
      setError('')
      return wardrobe
    } catch (err) {
      const message = err.response?.data?.detail
      setError(
        typeof message === 'string'
          ? message
          : 'Could not load your wardrobe.'
      )
      throw err
    } finally {
      setLoading(false)
    }
  }, [])

  return [items, setItems, refresh, loading, error]
}