import { useEffect, useState } from 'react'
import { initialWardrobe } from '../data/demoData.js'

const KEY = 'enstyra-demo-wardrobe'

function readWardrobe() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || 'null')
    return Array.isArray(saved) ? saved : initialWardrobe
  } catch {
    return initialWardrobe
  }
}

export default function useWardrobe() {
  const [items, setItems] = useState(readWardrobe)
  useEffect(() => {
    localStorage.setItem(KEY, JSON.stringify(items))
  }, [items])
  return [items, setItems]
}
