import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Search, BookOpen, Plus, Trash2, Pencil, Save, X } from 'lucide-react'
import { apiRequest } from '../services/api'
import { useAuth } from '../context/AuthContext'
import type { KnowledgeArticle } from '../types'
import { Badge, Button, Card, CardHeader, PageHeader } from '../components/common/ui'

interface SearchHit {
  id: string
  title: string
  category: string
  score: number
  text: string
}

const CATEGORIES = ['billing', 'refunds', 'account', 'login', 'subscription', 'technical', 'service', 'faq']

export function KnowledgeBase() {
  const { user } = useAuth()
  const qc = useQueryClient()
  const canEdit = user?.role === 'admin' || user?.role === 'agent'
  const canDelete = user?.role === 'admin'
  const [query, setQuery] = useState('')
  const [selected, setSelected] = useState<KnowledgeArticle | null>(null)
  const [searchResults, setSearchResults] = useState<SearchHit[] | null>(null)
  const [showAdd, setShowAdd] = useState(false)
  const [newId, setNewId] = useState('')
  const [newTitle, setNewTitle] = useState('')
  const [newCategory, setNewCategory] = useState('faq')
  const [newContent, setNewContent] = useState('')
  const [editing, setEditing] = useState(false)
  const [editTitle, setEditTitle] = useState('')
  const [editCategory, setEditCategory] = useState('faq')
  const [editContent, setEditContent] = useState('')
  const [kbFeedback, setKbFeedback] = useState('')

  const { data: articles = [] } = useQuery({
    queryKey: ['kb-articles'],
    queryFn: () => apiRequest<KnowledgeArticle[]>('/api/knowledge'),
  })

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<KnowledgeArticle>('/api/knowledge', {
        method: 'POST',
        body: JSON.stringify({
          article_id: newId.trim().toLowerCase(),
          title: newTitle.trim(),
          category: newCategory,
          content: newContent.trim(),
        }),
      }),
    onSuccess: (created) => {
      setShowAdd(false)
      setNewId('')
      setNewTitle('')
      setNewContent('')
      setSelected(created)
      setKbFeedback(`Published "${created.title}" and re-indexed RAG vectors.`)
      qc.invalidateQueries({ queryKey: ['kb-articles'] })
    },
    onError: (err) => setKbFeedback(err instanceof Error ? err.message : 'Failed to create article'),
  })

  const updateMutation = useMutation({
    mutationFn: () =>
      apiRequest<KnowledgeArticle>(`/api/knowledge/${selected!.article_id}`, {
        method: 'PUT',
        body: JSON.stringify({
          title: editTitle.trim(),
          category: editCategory,
          content: editContent.trim(),
        }),
      }),
    onSuccess: (updated) => {
      setSelected(updated)
      setEditing(false)
      setKbFeedback(`Updated "${updated.title}" and re-indexed RAG vectors.`)
      qc.invalidateQueries({ queryKey: ['kb-articles'] })
    },
    onError: (err) => setKbFeedback(err instanceof Error ? err.message : 'Failed to update article'),
  })

  const deleteMutation = useMutation({
    mutationFn: (articleId: string) => apiRequest(`/api/knowledge/${articleId}`, { method: 'DELETE' }),
    onSuccess: () => {
      setSelected(null)
      setEditing(false)
      setKbFeedback('Article archived and removed from RAG index.')
      qc.invalidateQueries({ queryKey: ['kb-articles'] })
    },
  })

  const searchMutation = useMutation({
    mutationFn: (q: string) =>
      apiRequest<{ mode: string; model: string; results: SearchHit[] }>('/api/knowledge/search', {
        method: 'POST',
        body: JSON.stringify({ query: q, k: 3 }),
      }),
    onSuccess: (res) => setSearchResults(res.results),
  })

  const startEdit = (art: KnowledgeArticle) => {
    setEditTitle(art.title)
    setEditCategory(art.category)
    setEditContent(art.content)
    setEditing(true)
  }

  return (
    <div>
      <PageHeader
        title={canEdit ? 'Knowledge Base & RAG Retrieval' : 'Help Center'}
        subtitle={
          canEdit
            ? `${articles.length} curated Markdown support articles indexed for cosine similarity retrieval.`
            : `Browse and search ${articles.length} official CloudPulse guides and policies.`
        }
        action={
          canEdit && (
            <Button onClick={() => setShowAdd((s) => !s)}>
              <Plus className="w-4 h-4" /> New Article
            </Button>
          )
        }
      />

      {kbFeedback && (
        <div className="mb-4 text-xs px-3 py-2 rounded-lg bg-blue-50 border border-blue-200 text-blue-800">{kbFeedback}</div>
      )}

      {canEdit && showAdd && (
        <Card className="p-4 mb-5 space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <input value={newId} onChange={(e) => setNewId(e.target.value)} placeholder="article-slug-id" className="px-3 py-2 text-sm border border-slate-300 rounded-lg font-mono" />
            <input value={newTitle} onChange={(e) => setNewTitle(e.target.value)} placeholder="Article title" className="px-3 py-2 text-sm border border-slate-300 rounded-lg" />
            <select value={newCategory} onChange={(e) => setNewCategory(e.target.value)} className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white">
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <textarea value={newContent} onChange={(e) => setNewContent(e.target.value)} rows={4} placeholder="Markdown content (min 20 characters)..." className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg font-mono" />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setShowAdd(false)}>Cancel</Button>
            <Button onClick={() => createMutation.mutate()} disabled={createMutation.isPending || !newId.trim() || !newTitle.trim() || newContent.trim().length < 20}>
              Publish &amp; Re-Index
            </Button>
          </div>
        </Card>
      )}

      <Card className="p-4 mb-6">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (query.trim()) searchMutation.mutate(query.trim())
          }}
          className="flex gap-2"
        >
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Test RAG similarity search (e.g. 'charged twice on my invoice')..."
              className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>
          <Button type="submit" disabled={searchMutation.isPending}>Retrieve Top-3</Button>
        </form>

        {searchResults && (
          <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-3">
            {searchResults.map((hit) => (
              <div key={hit.id} className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs">
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="font-mono font-semibold text-blue-700 truncate">{hit.id}</span>
                  <Badge variant={hit.score >= 0.3 ? 'success' : 'danger'}>{hit.score.toFixed(3)}</Badge>
                </div>
                <div className="font-medium text-slate-800 mb-1">{hit.title}</div>
                <p className="text-slate-600 line-clamp-3">{hit.text}</p>
              </div>
            ))}
          </div>
        )}
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-1 max-h-[560px] overflow-y-auto scrollbar-thin divide-y divide-slate-100">
          {articles.map((art) => (
            <button
              key={art.article_id}
              onClick={() => {
                setSelected(art)
                setEditing(false)
              }}
              className={`w-full text-left p-4 hover:bg-slate-50 transition ${selected?.article_id === art.article_id ? 'bg-blue-50' : ''}`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="text-xs font-mono text-blue-700">{art.article_id}</span>
                <Badge>{art.category}</Badge>
              </div>
              <div className="text-sm font-medium text-slate-900">{art.title}</div>
            </button>
          ))}
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader
            title={selected ? (editing ? `Editing: ${selected.article_id}` : selected.title) : 'Select an article'}
            subtitle={selected ? `Article ID: ${selected.article_id} · Category: ${selected.category}` : 'Browse or search knowledge base articles'}
            action={
              selected && (
                <div className="flex items-center gap-2">
                  {canEdit && !editing && (
                    <Button size="sm" variant="secondary" onClick={() => startEdit(selected)}>
                      <Pencil className="w-3.5 h-3.5" /> Edit
                    </Button>
                  )}
                  {canDelete && !editing && (
                    <Button
                      size="sm"
                      variant="danger"
                      onClick={() => deleteMutation.mutate(selected.article_id)}
                      disabled={deleteMutation.isPending}
                    >
                      <Trash2 className="w-3.5 h-3.5" /> Delete
                    </Button>
                  )}
                  <BookOpen className="w-4 h-4 text-blue-600" />
                </div>
              )
            }
          />
          {selected && editing ? (
            <div className="p-5 space-y-3">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <input
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  className="md:col-span-2 px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
                <select
                  value={editCategory}
                  onChange={(e) => setEditCategory(e.target.value)}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                >
                  {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <textarea
                value={editContent}
                onChange={(e) => setEditContent(e.target.value)}
                rows={12}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg font-mono"
              />
              <div className="flex justify-end gap-2">
                <Button variant="secondary" onClick={() => setEditing(false)}>
                  <X className="w-3.5 h-3.5" /> Cancel
                </Button>
                <Button
                  onClick={() => updateMutation.mutate()}
                  disabled={updateMutation.isPending || editTitle.trim().length < 3 || editContent.trim().length < 20}
                >
                  <Save className="w-3.5 h-3.5" /> Save &amp; Re-Index
                </Button>
              </div>
            </div>
          ) : (
            <div className="p-5 text-sm text-slate-700 whitespace-pre-wrap max-h-[480px] overflow-y-auto scrollbar-thin">
              {selected ? selected.content : 'Click any article on the left to read its full grounded Markdown content.'}
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
