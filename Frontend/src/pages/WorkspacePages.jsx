
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowRight,
  Check,
  ChevronRight,
  CircleHelp,
  CloudUpload,
  Heart,
  Leaf,
  Plus,
  Search,
  Shirt,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  X,
  RefreshCw,
} from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import useAuth from '../hooks/useAuth.js'
import useWardrobe from '../hooks/useWardrobe.js'
import api from '../services/api.js'
import { categories, outfitIdeas, trendColours } from '../data/demoData.js'


function PageIntro({ label, title, description, action }) {
  return (
    <header className="page-intro">
      <div>
        <p className="eyebrow">{label}</p>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action}
    </header>
  )
}


function getItemImage(item) {
  return item.image_url || item.image || ''
}


function getItemColour(item) {
  return item.colour || item.color || 'Unspecified'
}


function ClothingCard({ item, onEdit }) {
  return (
    <article className="clothing-card">
      <button
        className="clothing-photo"
        onClick={() => onEdit(item)}
        aria-label={`Edit ${item.name}`}
      >
        <img
          src={getItemImage(item)}
          alt={item.name}
          loading="lazy"
        />
        <span><SlidersHorizontal size={15} /></span>
      </button>

      <div className="clothing-caption">
        <div>
          <strong>{item.name}</strong>
          <small>{item.category} · {getItemColour(item)}</small>
        </div>
        <small>{item.wears || 0} wears</small>
      </div>
    </article>
  )
}


function OutfitCard({ outfit, saved, onSave }) {
  return (
    <article className="outfit-card">
      <div className="outfit-photo">
        <img
          src={outfit.image}
          alt={`${outfit.name} inspiration`}
          loading="lazy"
        />

        <span className="outfit-type">{outfit.type}</span>

        <button
          aria-label={saved ? 'Unsave outfit' : 'Save outfit'}
          onClick={() => onSave(outfit.id)}
          className={saved ? 'save-outfit saved' : 'save-outfit'}
        >
          <Heart size={17} fill={saved ? 'currentColor' : 'none'} />
        </button>
      </div>

      <div className="outfit-info">
        <h3>{outfit.name}</h3>
        <p>{outfit.note}</p>

        <div>
          {outfit.pieces.map((piece) => (
            <span key={piece}>{piece}</span>
          ))}
        </div>
      </div>
    </article>
  )
}


function RecommendationProductImage({ imageUrl, productName }) {
  const [unavailable, setUnavailable] = useState(!imageUrl)

  if (unavailable) {
    return (
      <div className="recommendation-product__placeholder">
        Image unavailable
      </div>
    )
  }

  return (
    <img
      src={imageUrl}
      alt={productName}
      loading="lazy"
      onError={() => setUnavailable(true)}
    />
  )
}


function RecommendationProductCard({
  item,
  outfit,
  index,
  fashionContext,
  saved,
  onSave,
}) {
  const image = item.external_images?.[0]
  const imageUrl = image?.thumbnail_url || image?.image_url
  const productName = item.name || image?.title || 'Recommended product'
  const items = outfit.items || []
  const outfitId =
    outfit.saved_signature ||
    outfit.id ||
    items.map((product) => product.id).sort().join('|') ||
    `outfit-${index}`
  const score = outfit.compatibility_score == null
    ? Number.NaN
    : Number(outfit.compatibility_score)
  const scoreLabel = Number.isFinite(score)
    ? `${score.toFixed(1)}% match`
    : 'Model match unavailable'

  const contextLabel = fashionContext === 'streetwear'
    ? 'Streetwear'
    : 'College wear'

  return (
    <article className="recommendation-product recommendation-product--single">
      <header className="recommendation-product__header">
        <p className="eyebrow">
          {contextLabel} · Combination {String(index + 1).padStart(2, '0')}
        </p>
        <span className="compatibility-score">{scoreLabel}</span>
        <button
          aria-label={saved ? 'Unsave product combination' : 'Save product combination'}
          onClick={() => onSave(outfitId)}
          className={saved ? 'save-outfit saved' : 'save-outfit'}
        >
          <Heart size={17} fill={saved ? 'currentColor' : 'none'} />
        </button>
      </header>

      {image?.source_url ? (
        <a
          className="recommendation-product__image"
          href={image.source_url}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={`View ${productName} product source`}
        >
          <RecommendationProductImage
            imageUrl={imageUrl}
            productName={productName}
          />
        </a>
      ) : (
        <div className="recommendation-product__image">
          <RecommendationProductImage
            imageUrl={imageUrl}
            productName={productName}
          />
        </div>
      )}

      <div className="recommendation-product__details">
        <h3 title={productName}>{productName}</h3>
        <p className="recommendation-product__meta">
          {[
            item.category,
            item.color || item.colour || 'Colour in listing',
          ].filter(Boolean).join(' · ')}
        </p>
        <p>
          {[item.style, item.description].filter(Boolean).join(' · ') ||
            'Selected to complement the chosen fashion context.'}
        </p>
        {image?.source && <small>{image.source}</small>}
        {outfit.inspired_by && (
          <small className="recommendation-product__inspiration">
            Inspired by your {[outfit.inspired_by.color, outfit.inspired_by.name, outfit.inspired_by.category]
              .filter(Boolean)
              .join(' ')}
          </small>
        )}
        {outfit.styling_note && (
          <p className="recommendation-product__explanation">
            {outfit.styling_note}
          </p>
        )}
      </div>
    </article>
  )
}


function ItemDialog({ item, onClose, onSave, onDelete }) {
  const [name, setName] = useState(item?.name || '')
  const [category, setCategory] = useState(item?.category || 'Tops')
  const [colour, setColour] = useState(getItemColour(item || {}))

  function submit(event) {
    event.preventDefault()

    if (!name.trim()) return

    onSave({
      ...item,
      id: item?.id || Date.now(),
      name: name.trim(),
      category,
      colour: colour.trim() || 'Unspecified',
      image: getItemImage(item || {}),
      wears: item?.wears || 0,
    })
  }

  return (
    <div
      className="modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <section
        className="item-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dialog-title"
      >
        <header>
          <div>
            <p className="eyebrow">YOUR DIGITAL CLOSET</p>
            <h2 id="dialog-title">
              {item ? 'Edit this piece' : 'Add a piece'}
            </h2>
          </div>

          <button
            className="icon-button"
            onClick={onClose}
            aria-label="Close dialog"
          >
            <X size={18} />
          </button>
        </header>

        <form onSubmit={submit}>
          <label className="form-field">
            <span>Piece name</span>
            <input
              autoFocus
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="e.g. Linen button-up"
              required
            />
          </label>

          <div className="form-row">
            <label className="form-field">
              <span>Category</span>
              <select
                value={category}
                onChange={(event) => setCategory(event.target.value)}
              >
                {categories.slice(1).map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>

            <label className="form-field">
              <span>Colour</span>
              <input
                value={colour}
                onChange={(event) => setColour(event.target.value)}
                placeholder="e.g. Warm ivory"
              />
            </label>
          </div>

          <footer>
            {item && (
              <button
                className="button button-danger"
                type="button"
                onClick={() => onDelete(item.id)}
              >
                <Trash2 size={15} /> Delete piece
              </button>
            )}

            <button className="button button-dark" type="submit">
              {item ? 'Save changes' : 'Add to wardrobe'}
              <ArrowRight size={15} />
            </button>
          </footer>
        </form>
      </section>
    </div>
  )
}


export function Dashboard() {
  const { user } = useAuth()
  const [items] = useWardrobe()
  const [saved, setSaved] = useState([])

  const firstName = user?.name?.split(' ')[0] || 'Alex'

  function save(id) {
    const wasSaved = saved.includes(id)

    setSaved((current) =>
      wasSaved
        ? current.filter((value) => value !== id)
        : [...current, id]
    )

    toast.success(
      wasSaved
        ? 'Removed from saved outfits'
        : 'Outfit saved for later'
    )
  }

  return (
    <div className="page-stack">
      <section className="welcome-panel">
        <div>
          <p className="eyebrow">YOUR PERSONAL STYLE SPACE</p>
          <h1>Good morning, {firstName}.</h1>

          <p>
            A fresh day, a familiar wardrobe, and new ways to bring them together.
          </p>

          <div className="welcome-actions">
            <Link className="button button-dark" to="/recommendations">
              Explore today’s outfits <ArrowRight size={15} />
            </Link>

            <Link className="text-link" to="/wardrobe">
              Visit your wardrobe
            </Link>
          </div>
        </div>

        <img
          src="https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=850&q=85"
          alt="Everyday outfit inspiration"
        />
      </section>

      <section className="stats-grid">
        <article>
          <Shirt />
          <small>Pieces in your wardrobe</small>
          <strong>{items.length}</strong>
          <span>Growing at your pace</span>
        </article>

        <article>
          <Sparkles />
          <small>Outfit ideas</small>
          <strong>AI</strong>
          <span>Powered by your wardrobe</span>
        </article>

        <article>
          <Heart />
          <small>Most-worn category</small>
          <strong>Tops</strong>
          <span>8 pieces in rotation</span>
        </article>

        <article>
          <Leaf />
          <small>Your style direction</small>
          <strong>Soft classic</strong>
          <span>Based on your preferences</span>
        </article>
      </section>

      <section className="page-section">
        <div className="section-title">
          <h2>Recently in your wardrobe</h2>
          <Link to="/wardrobe">
            See all pieces <ArrowRight size={14} />
          </Link>
        </div>

        <div className="mini-wardrobe">
          {items.slice(0, 4).map((item) => (
            <Link key={item.id} to="/wardrobe">
              <img src={getItemImage(item)} alt={item.name} />
              <strong>{item.name}</strong>
              <small>{getItemColour(item)} · Recently added</small>
            </Link>
          ))}
        </div>
      </section>

      <section className="page-section">
        <div className="section-title">
          <h2>A few ways to wear it</h2>
          <Link to="/recommendations">
            See outfit ideas <ArrowRight size={14} />
          </Link>
        </div>

        <div className="outfit-grid dashboard-outfits">
          {outfitIdeas.slice(0, 2).map((outfit) => (
            <OutfitCard
              key={outfit.id}
              outfit={outfit}
              saved={saved.includes(outfit.id)}
              onSave={save}
            />
          ))}
        </div>
      </section>

      <section className="dashboard-trend">
        <div>
          <p className="eyebrow">
            <Sparkles size={13} /> SEASONAL COLOUR NOTES · SAMPLE INSIGHTS
          </p>

          <h2>Soft neutrals, worn your way.</h2>

          <p>
            A little inspiration from this season’s quieter palette. Pair it
            with the pieces that already feel like you.
          </p>
        </div>

        <div className="swatch-row">
          {trendColours.map((trend) => (
            <div key={trend.name}>
              <span style={{ backgroundColor: trend.colour }} />
              <small>{trend.name}</small>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}


export function Wardrobe() {
  const [items, , refresh, loading, error] = useWardrobe()

  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('All items')
  const [colour, setColour] = useState('All colours')
  const [dialog, setDialog] = useState(null)

  const colours = [
    'All colours',
    ...new Set(items.map(getItemColour)),
  ]

  const filtered = useMemo(
    () =>
      items.filter(
        (item) =>
          (category === 'All items' || item.category === category) &&
          (colour === 'All colours' || getItemColour(item) === colour) &&
          `${item.name} ${item.category} ${getItemColour(item)}`
            .toLowerCase()
            .includes(search.toLowerCase())
      ),
    [items, search, category, colour]
  )

  async function saveItem(item) {
    try {
      if (item.id && items.some((existing) => existing.id === item.id)) {
        await api.put(`/clothing/${item.id}`, {
          name: item.name,
          category: item.category,
          color: item.colour,
          pattern: item.pattern || null,
          season: item.season || null,
        })
      } else {
        await api.post('/clothing', {
          name: item.name,
          category: item.category,
          color: item.colour,
          pattern: null,
          season: null,
        })
      }

      await refresh()
      setDialog(null)
      toast.success('Wardrobe updated')
    } catch (err) {
      toast.error(
        err.response?.data?.detail || 'Could not save this clothing item.'
      )
    }
  }

  async function deleteItem(id) {
    try {
      await api.delete(`/clothing/${id}`)
      await refresh()
      setDialog(null)
      toast.success('Piece removed from your wardrobe')
    } catch (err) {
      toast.error(
        err.response?.data?.detail || 'Could not delete this clothing item.'
      )
    }
  }

  return (
    <div className="page-stack">
      <PageIntro
        label="YOUR DIGITAL CLOSET"
        title="Your wardrobe."
        description={`${items.length} pieces, and plenty of ways to make them feel new.`}
        action={
          <Link className="button button-dark" to="/upload">
            <Plus size={16} /> Add a piece
          </Link>
        }
      />

      <div className="wardrobe-controls">
        <label className="search-control">
          <Search size={16} />
          <input
            placeholder="Search your wardrobe"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>

        <label>
          Category
          <select
            value={category}
            onChange={(event) => setCategory(event.target.value)}
          >
            {categories.map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
        </label>

        <label>
          Colour
          <select
            value={colour}
            onChange={(event) => setColour(event.target.value)}
          >
            {colours.map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
        </label>
      </div>

      <p className="results-count">
        {filtered.length} pieces <span>·</span>{' '}
        {category === 'All items'
          ? 'Showing everything'
          : `Showing ${category.toLowerCase()}`}
      </p>

      {loading ? (
        <div className="empty-state">
          <p>Loading your wardrobe...</p>
        </div>
      ) : error ? (
        <div className="empty-state">
          <h2>Could not load your wardrobe</h2>
          <p>{error}</p>

          <button className="button button-outline" onClick={refresh}>
            <RefreshCw size={15} /> Try again
          </button>
        </div>
      ) : filtered.length ? (
        <div className="wardrobe-grid">
          {filtered.map((item) => (
            <ClothingCard
              key={item.id}
              item={item}
              onEdit={setDialog}
            />
          ))}
        </div>
      ) : (
        <div className="empty-state">
          <Search size={22} />
          <h2>No pieces found</h2>
          <p>Try a different search or filter, or add a new piece.</p>

          <button
            className="button button-outline"
            onClick={() => {
              setSearch('')
              setCategory('All items')
              setColour('All colours')
            }}
          >
            Clear filters
          </button>
        </div>
      )}

      {dialog !== null && (
        <ItemDialog
          item={dialog.id ? dialog : null}
          onClose={() => setDialog(null)}
          onSave={saveItem}
          onDelete={deleteItem}
        />
      )}
    </div>
  )
}


export function Upload() {
  const inputRef = useRef(null)
  const [, , refresh] = useWardrobe()
  const navigate = useNavigate()

  const [file, setFile] = useState(null)
  const [error, setError] = useState('')
  const [dragging, setDragging] = useState(false)
  const [name, setName] = useState('')
  const [category, setCategory] = useState('Tops')
  const [colour, setColour] = useState('')
  const [uploading, setUploading] = useState(false)

  function selectFile(selected) {
    setError('')

    if (!selected) return

    const allowedTypes = [
      'image/jpeg',
      'image/png',
      'image/webp',
    ]

    const allowedExtensions = /\.(jpe?g|png|webp)$/i

    if (
      !allowedTypes.includes(selected.type) &&
      !allowedExtensions.test(selected.name)
    ) {
      setError('Choose a JPG, PNG or WebP image.')
      return
    }

    if (selected.size > 10 * 1024 * 1024) {
      setError('Choose an image smaller than 10 MB.')
      return
    }

    if (file?.url) URL.revokeObjectURL(file.url)

    setFile({
      raw: selected,
      url: URL.createObjectURL(selected),
    })

    if (!name) {
      setName(
        selected.name
          .replace(/\.[^.]+$/, '')
          .replace(/[-_]/g, ' ')
      )
    }
  }

  function removeFile() {
    if (file?.url) URL.revokeObjectURL(file.url)

    setFile(null)

    if (inputRef.current) {
      inputRef.current.value = ''
    }
  }

  async function saveUpload(event) {
    event.preventDefault()

    if (!file || !name.trim() || uploading) return

    setUploading(true)
    setError('')

    let createdItem = null

    try {
      const itemResponse = await api.post('/clothing', {
        name: name.trim(),
        category,
        color: colour.trim() || null,
        pattern: null,
        season: null,
      })

      createdItem = itemResponse.data

      const signatureResponse = await api.post(
        '/clothing/upload-signature'
      )

      const signature = signatureResponse.data

      const formData = new FormData()
      formData.append('file', file.raw)
      formData.append('api_key', signature.api_key)
      formData.append('timestamp', String(signature.timestamp))
      formData.append('signature', signature.signature)
      formData.append('folder', signature.folder)

      const cloudinaryResponse = await fetch(signature.upload_url, {
        method: 'POST',
        body: formData,
      })

      const cloudinaryData = await cloudinaryResponse.json()

      if (!cloudinaryResponse.ok) {
        throw new Error(
          cloudinaryData.error?.message ||
          'Cloudinary image upload failed.'
        )
      }

      if (!cloudinaryData.public_id) {
        throw new Error('Cloudinary did not return an image ID.')
      }

      await api.post(
        `/clothing/${createdItem.id}/image`,
        {
          public_id: cloudinaryData.public_id,
        },
        {
          timeout: 120000,
        }
      )

      await refresh()

      toast.success('Image analysed and added to your wardrobe.')

      if (file?.url) URL.revokeObjectURL(file.url)

      setFile(null)
      setName('')
      setColour('')

      if (inputRef.current) {
        inputRef.current.value = ''
      }

      navigate('/wardrobe')
    } catch (err) {
      const detail = err.response?.data?.detail

      const message =
        typeof detail === 'string'
          ? detail
          : err.message || 'Upload failed. Please try again.'

      if (createdItem) {
        try {
          await api.delete(`/clothing/${createdItem.id}`)
        } catch {
          // Keep the original image-processing error visible to the user.
        }
        setError(
          `Image processing failed: ${message} No incomplete wardrobe record was kept.`
        )
      } else {
        setError(message)
      }
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="page-stack">
      <PageIntro
        label="MAKE IT YOURS"
        title="Add a piece."
        description="Bring a favourite into your digital wardrobe. A clear photo is all you need to get started."
      />

      <div className="upload-layout">
        <section className="upload-panel">
          <div className="section-title">
            <h2>Choose a photo</h2>
            <span className="step-number">01</span>
          </div>

          <p className="helper-text">
            Photograph one item at a time for the clearest view.
          </p>

          {file ? (
            <div className="upload-preview">
              <img
                src={file.url}
                alt="Selected clothing item preview"
              />

              <button
                className="remove-image"
                onClick={removeFile}
                aria-label="Remove uploaded image"
                disabled={uploading}
              >
                <X size={18} />
              </button>
            </div>
          ) : (
            <button
              className={`drop-zone${dragging ? ' dragging' : ''}`}
              onClick={() => inputRef.current?.click()}
              onDragOver={(event) => {
                event.preventDefault()
                setDragging(true)
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault()
                setDragging(false)
                selectFile(event.dataTransfer.files[0])
              }}
              disabled={uploading}
            >
              <CloudUpload size={27} />
              <strong>Drop an image here, or <u>browse</u></strong>
              <small>JPG, PNG or WebP · 10 MB max</small>
            </button>
          )}

          <input
            ref={inputRef}
            className="visually-hidden"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={(event) => selectFile(event.target.files[0])}
            disabled={uploading}
          />

          {error && (
            <p role="alert" className="form-error">{error}</p>
          )}

          {file && (
            <form className="upload-details" onSubmit={saveUpload}>
              <label className="form-field">
                <span>Piece name</span>
                <input
                  required
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  placeholder="e.g. Linen shirt"
                  disabled={uploading}
                />
              </label>

              <div className="form-row">
                <label className="form-field">
                  <span>Category</span>
                  <select
                    value={category}
                    onChange={(event) => setCategory(event.target.value)}
                    disabled={uploading}
                  >
                    {categories.slice(1).map((value) => (
                      <option key={value}>{value}</option>
                    ))}
                  </select>
                </label>

                <label className="form-field">
                  <span>Colour</span>
                  <input
                    value={colour}
                    onChange={(event) => setColour(event.target.value)}
                    placeholder="e.g. Ivory"
                    disabled={uploading}
                  />
                </label>
              </div>

              <button
                className="button button-dark full-button"
                type="submit"
                disabled={uploading}
              >
                {uploading
                  ? 'Uploading and analysing...'
                  : 'Add to wardrobe'}

                {!uploading && <ArrowRight size={15} />}
              </button>
            </form>
          )}

          <p className="upload-hint">
            <CircleHelp size={15} />
            Your image is securely uploaded to Cloudinary and analysed by ENSTYRA's clothing AI.
          </p>
        </section>

        <aside className="upload-aside">
          <p className="eyebrow">WHAT HAPPENS NEXT?</p>

          <ol>
            <li>
              <b>01</b>
              <div>
                <strong>Choose your photo</strong>
                <p>Start with a clear image of a single piece.</p>
              </div>
            </li>

            <li>
              <b>02</b>
              <div>
                <strong>AI analyses your clothing</strong>
                <p>ENSTYRA analyses the image while preserving the category you choose.</p>
              </div>
            </li>

            <li>
              <b>03</b>
              <div>
                <strong>Build your digital wardrobe</strong>
                <p>Your analysed clothing item is saved to your personal wardrobe.</p>
              </div>
            </li>
          </ol>

          <div className="demo-note">
            <Sparkles size={16} />
            <p>
              <strong>Powered by ENSTYRA AI</strong>
              <br />
              Your clothing image is processed by the backend's computer-vision pipeline.
            </p>
          </div>
        </aside>
      </div>
    </div>
  )
}

function readSavedRecommendations(userId) {
  if (!userId) return []

  try {
    const saved = JSON.parse(
      localStorage.getItem(`enstyra-saved-recommendations:${userId}`) || '[]'
    )
    return Array.isArray(saved) ? saved : []
  } catch {
    return []
  }
}


export function Recommendations() {
  const { user } = useAuth()
  const [fashionContext, setFashionContext] = useState(
    user?.style_preferences?.fashion_context || 'streetwear'
  )
  const savedStorageKey = user?.id
    ? `enstyra-saved-recommendations:${user.id}`
    : null
  const [sections, setSections] = useState([])
  const [saved, setSaved] = useState(() => readSavedRecommendations(user?.id))
  const savedRef = useRef(saved)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const loadRecommendations = useCallback(async () => {
    setLoading(true)
    setError('')
    setMessage('')

    try {
      const response = await api.get('/clothing/recommendations', {
        params: {
          top_k: 10,
          saved_signatures: savedRef.current.join(','),
          fashion_context: fashionContext,
        },
        timeout: 180000,
      })

      if (Array.isArray(response.data.recommendation_sections)) {
        setSections(response.data.recommendation_sections)
      } else {
        const existing = response.data.recommendations || []
        setSections(existing.length ? [{
          id: 'complete_wardrobe',
          title: 'Complete Your Wardrobe',
          recommendations: existing,
        }] : [])
      }
      setMessage(response.data.message || '')
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to generate outfit recommendations. Please try again.'
      )

      setSections([])
    } finally {
      setLoading(false)
    }
  }, [fashionContext])

  useEffect(() => {
    let active = true

    async function fetchInitialRecommendations() {
      setLoading(true)
      setError('')
      setMessage('')

      try {
        const response = await api.get('/clothing/recommendations', {
          params: {
            top_k: 10,
            saved_signatures: savedRef.current.join(','),
            fashion_context: fashionContext,
          },
          timeout: 180000,
        })

        if (!active) return

        const data = response.data
        setSections(
          Array.isArray(data.recommendation_sections)
            ? data.recommendation_sections
            : data.recommendations?.length
              ? [{
                  id: 'complete_wardrobe',
                  title: 'Complete Your Wardrobe',
                  recommendations: data.recommendations,
                }]
              : []
        )
        setMessage(data.message || '')
        setError('')
      } catch (err) {
        if (!active) return
        const detail = err.response?.data?.detail
        setError(
          typeof detail === 'string'
            ? detail
            : 'Unable to generate outfit recommendations. Please try again.'
        )
        setSections([])
      } finally {
        if (active) setLoading(false)
      }
    }

    fetchInitialRecommendations()

    return () => {
      active = false
    }
  }, [fashionContext])

  function save(id) {
    const wasSaved = savedRef.current.includes(id)
    const next = wasSaved
      ? savedRef.current.filter((value) => value !== id)
      : [...savedRef.current, id]
    savedRef.current = next
    setSaved(next)
    if (savedStorageKey) {
      localStorage.setItem(savedStorageKey, JSON.stringify(next))
    }

    toast.success(
      wasSaved
        ? 'Removed from saved outfits'
        : 'Outfit saved for later'
    )
  }

  return (
    <div className="page-stack">
      <PageIntro
        label="AI-POWERED STYLING"
        title="Find your next favourite."
        description="Explore focused streetwear and college-wear products, matched to your wardrobe and preferences."
        action={
          <button
            className="button button-outline"
            onClick={loadRecommendations}
            disabled={loading}
          >
            <RefreshCw size={15} />
            {loading ? 'Generating...' : 'Refresh suggestions'}
          </button>
        }
      />

      <div className="demo-banner">
        <Sparkles size={17} />

        <p>
          <strong>Explore one style context at a time.</strong>
          <br />
          Product searches follow your selected context. Outfit Transformer V2
          scores each proposed combination; only external product images are shown.
        </p>

        <Link to="/wardrobe">
          Edit wardrobe details <ArrowRight size={14} />
        </Link>
      </div>

      <div className="fashion-context-switch" role="group" aria-label="Recommendation fashion context">
        <span>Explore</span>
        <button
          type="button"
          aria-pressed={fashionContext === 'streetwear'}
          className={fashionContext === 'streetwear' ? 'active' : ''}
          onClick={() => setFashionContext('streetwear')}
        >
          Streetwear
        </button>
        <button
          type="button"
          aria-pressed={fashionContext === 'college_wear'}
          className={fashionContext === 'college_wear' ? 'active' : ''}
          onClick={() => setFashionContext('college_wear')}
        >
          College wear
        </button>
      </div>

      {loading && (
        <div className="empty-state">
          <Sparkles size={24} />
          <h2>Finding your combinations...</h2>
          <p>
            Our AI stylist is matching external products with your preferences
            and wardrobe. This may take a little longer the first time.
          </p>
        </div>
      )}

      {!loading && error && (
        <div className="empty-state">
          <CircleHelp size={24} />
          <h2>Recommendations unavailable</h2>
          <p>{error}</p>

          <button
            className="button button-dark"
            onClick={loadRecommendations}
          >
            Try again <ArrowRight size={15} />
          </button>
        </div>
      )}

      {!loading && !error && !sections.some(
        (section) => section.recommendations?.length > 0
      ) && (
        <div className="empty-state">
          <Shirt size={24} />
          <h2>No combinations yet</h2>

          <p>
            {message ||
              `No ${fashionContext === 'streetwear' ? 'streetwear' : 'college-wear'} product combinations are available yet. Try the other context or update your wardrobe and profile preferences.`}
          </p>

          <Link className="button button-dark" to="/upload">
            Add clothing <ArrowRight size={15} />
          </Link>
        </div>
      )}

      {!loading && !error && sections.some(
        (section) => section.recommendations?.length > 0
      ) && (
        <>
          {sections.map((section) => {
            const productCards = (section.recommendations || []).flatMap(
              (outfit, index) => {
                const outfitId =
                  outfit.saved_signature ||
                  outfit.id ||
                  outfit.items?.map((item) => item.id).sort().join('|') ||
                  `${section.id}-${index}`

                return (outfit.items || []).map((item) => ({
                  key: `${outfitId}:${item.id}`,
                  outfitId,
                  outfit,
                  item,
                  index,
                }))
              }
            )

            return (
              <section className="recommendation-section" key={section.id}>
                <header className="recommendation-section__header">
                  <div>
                    <p className="eyebrow">PERSONALISED SHOPPING</p>
                    <h2>{section.title}</h2>
                  </div>
                  <span>{productCards.length} products</span>
                </header>

                {productCards.length ? (
                  <div className="recommendations-grid">
                    {productCards.map((card) => (
                      <RecommendationProductCard
                        key={card.key}
                        item={card.item}
                        outfit={card.outfit}
                        index={card.index}
                        fashionContext={fashionContext}
                        saved={saved.includes(card.outfitId)}
                        onSave={save}
                      />
                    ))}
                  </div>
                ) : (
                  <p className="recommendation-section__empty">
                    {section.message || 'No suitable products found for this section yet.'}
                  </p>
                )}
              </section>
            )
          })}

          {saved.length > 0 && (
            <p className="saved-note">
              <Heart size={14} fill="currentColor" />{' '}
              {saved.length} saved for later
            </p>
          )}
        </>
      )}
    </div>
  )
}

const styleChoices = [
  'Relaxed classic',
  'Minimal',
  'Creative',
  'Romantic',
  'Sporty',
  'Eclectic',
]

const paletteChoices = [
  'Neutrals',
  'Earth tones',
  'Cool colours',
  'Warm colours',
  'A little of everything',
]


function readPreferences(userId, profilePreferences) {
  const defaults = {
    styles: ['Relaxed classic', 'Minimal'],
    colours: ['Neutrals', 'Earth tones'],
    occasion: 'A little bit of everything',
    fashion_context: 'streetwear',
  }

  if (profilePreferences) {
    return { ...defaults, ...profilePreferences }
  }

  try {
    return (
      JSON.parse(
        localStorage.getItem(`enstyra-style-preferences:${userId}`) || 'null'
      ) || defaults
    )
  } catch {
    return defaults
  }
}


export function Profile() {
  const { user, updateProfile } = useAuth()

  const [preferences, setPreferences] = useState(() =>
    readPreferences(user?.id, user?.style_preferences)
  )
  const [name, setName] = useState(user?.name || '')
  const [gender, setGender] = useState(user?.gender || '')

  function toggle(key, value) {
    const next = {
      ...preferences,
      [key]: preferences[key].includes(value)
        ? preferences[key].filter((choice) => choice !== value)
        : [...preferences[key], value],
    }

    setPreferences(next)
  }

  async function save(event) {
    event.preventDefault()

    if (!name.trim()) {
      return toast.error('Please enter your name')
    }

    try {
      const updatedProfile = await updateProfile({
        name: name.trim(),
        gender: gender || null,
        style_preferences: preferences,
      })

      localStorage.setItem(
        `enstyra-style-preferences:${updatedProfile.id}`,
        JSON.stringify(preferences)
      )

      toast.success('Your profile and style preferences are saved')
    } catch (error) {
      toast.error(
        error.response?.data?.detail || 'Unable to save your profile'
      )
    }
  }

  return (
    <div className="page-stack">
      <PageIntro
        label="YOUR PERSONAL STYLE"
        title="A little about you."
        description="Your preferences help make this space feel more like your own."
        action={
          <Link className="button button-outline" to="/settings">
            Account settings <ChevronRight size={15} />
          </Link>
        }
      />

      <div className="profile-layout">
        <form className="profile-card" onSubmit={save}>
          <div className="profile-identity">
            <span className="profile-avatar">
              {(name || 'A').slice(0, 1).toUpperCase()}
            </span>

            <div>
              <h2>{name || 'Your profile'}</h2>
              <p>{user?.email}</p>
              <span className="demo-badge">DEMO PROFILE</span>
            </div>
          </div>

          <label className="form-field">
            <span>Your name</span>
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </label>

          <label className="form-field">
            <span>Gender</span>
            <select value={gender} onChange={(event) => setGender(event.target.value)}>
              <option value="">Not specified</option>
              <option value="male">Male</option>
              <option value="female">Female</option>
              <option value="prefer_not_to_say">Prefer not to say</option>
            </select>
          </label>

          <label className="form-field">
            <span>Preferred fashion context</span>
            <select
              value={preferences.fashion_context || 'streetwear'}
              onChange={(event) =>
                setPreferences({
                  ...preferences,
                  fashion_context: event.target.value,
                })
              }
            >
              <option value="streetwear">Streetwear</option>
              <option value="college_wear">College wear</option>
            </select>
          </label>

          <section className="preference-group">
            <h3>How would you describe your style?</h3>
            <p>Choose as many as feel right.</p>

            <div className="choice-chips">
              {styleChoices.map((choice) => (
                <button
                  type="button"
                  key={choice}
                  onClick={() => toggle('styles', choice)}
                  className={
                    preferences.styles.includes(choice) ? 'chosen' : ''
                  }
                >
                  {preferences.styles.includes(choice) && (
                    <Check size={12} />
                  )}
                  {choice}
                </button>
              ))}
            </div>
          </section>

          <section className="preference-group">
            <h3>Colours you tend to reach for</h3>
            <p>We’ll keep your palette in mind.</p>

            <div className="choice-chips">
              {paletteChoices.map((choice) => (
                <button
                  type="button"
                  key={choice}
                  onClick={() => toggle('colours', choice)}
                  className={
                    preferences.colours.includes(choice) ? 'chosen' : ''
                  }
                >
                  {preferences.colours.includes(choice) && (
                    <Check size={12} />
                  )}
                  {choice}
                </button>
              ))}
            </div>
          </section>

          <label className="form-field">
            <span>What are you usually dressing for?</span>

            <select
              value={preferences.occasion}
              onChange={(event) =>
                setPreferences({
                  ...preferences,
                  occasion: event.target.value,
                })
              }
            >
              <option>A little bit of everything</option>
              <option>Work and weekdays</option>
              <option>Time off and weekends</option>
              <option>Special occasions</option>
            </select>
          </label>

          <button className="button button-dark">
            Save preferences <ArrowRight size={15} />
          </button>
        </form>

        <aside className="profile-aside">
          <Sparkles size={20} />
          <h3>Your style, your call.</h3>

          <p>
            Your personal taste remains the most important signal. Gender is
            optional and only personalises product searches.
          </p>

          <img
            src="https://images.unsplash.com/photo-1529139574466-a303027c1d8b?auto=format&fit=crop&w=650&q=85"
            alt="Personal style inspiration"
          />
        </aside>
      </div>
    </div>
  )
}


export function Settings() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const [updates, setUpdates] = useState(true)

  function logout() {
    signOut()
    navigate('/login')
  }

  return (
    <div className="page-stack">
      <PageIntro
        label="YOUR ACCOUNT"
        title="Settings."
        description="Manage your account and the way you hear from ENSTYRA."
      />

      <div className="settings-list">
        <section>
          <p className="eyebrow">ACCOUNT DETAILS</p>

          <div>
            <span>
              <strong>Name</strong>
              <small>{user?.name}</small>
            </span>

            <Link to="/profile">
              Edit profile <ChevronRight size={14} />
            </Link>
          </div>

          <div>
            <span>
              <strong>Email address</strong>
              <small>{user?.email}</small>
            </span>

            <span className="demo-badge">DEMO ACCOUNT</span>
          </div>

          <div>
            <span>
              <strong>Password</strong>
              <small>Never displayed</small>
            </span>

            <span>Protected</span>
          </div>
        </section>

        <section>
          <p className="eyebrow">COMMUNICATIONS</p>

          <div>
            <span>
              <strong>Occasional notes from ENSTYRA</strong>
              <small>Thoughtful updates and wardrobe inspiration.</small>
            </span>

            <button
              className={`toggle${updates ? ' on' : ''}`}
              aria-label="Toggle email updates"
              aria-pressed={updates}
              onClick={() => setUpdates(!updates)}
            >
              <i />
            </button>
          </div>
        </section>

        <section>
          <p className="eyebrow">YOUR SESSION</p>

          <div>
            <span>
              <strong>Sign out</strong>
              <small>End your session on this device.</small>
            </span>

            <button className="button button-outline" onClick={logout}>
              Sign out <ArrowRight size={14} />
            </button>
          </div>
        </section>
      </div>
    </div>
  )
}


export function NotFound() {
  return (
    <main className="not-found">
      <p className="eyebrow">404 · NOT FOUND</p>
      <h1>This page isn’t in your wardrobe.</h1>
      <p>Let’s get you back to something familiar.</p>

      <Link className="button button-dark" to="/">
        Return home <ArrowRight size={15} />
      </Link>
    </main>
  )
}
