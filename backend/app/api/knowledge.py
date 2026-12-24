"""Knowledge Base CRUD & semantic search REST API endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import KnowledgeArticle, User
from app.database.schemas import (
    KnowledgeArticleCreate,
    KnowledgeArticleOut,
    KnowledgeArticleUpdate,
    KnowledgeSearchRequest,
)
from app.middleware.authentication import get_current_user, require_roles
from app.services.audit import write_audit_event
from app.services.kb import KBServiceError, get_kb_engine

router = APIRouter(prefix="/api/knowledge", tags=["Knowledge Base"])


def _reindex_from_db(db: Session) -> None:
    rows = db.query(KnowledgeArticle).filter(KnowledgeArticle.is_active.is_(True)).all()
    payload = [
        {
            "article_id": r.article_id,
            "title": r.title,
            "category": r.category,
            "content": r.content,
        }
        for r in rows
    ]
    engine = get_kb_engine()
    if payload:
        engine.load_from_articles_list(payload)


@router.get("")
def list_articles(
    category: str = Query(default=""),
    search: str = Query(default=""),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(KnowledgeArticle).filter(KnowledgeArticle.is_active.is_(True))
    if category:
        q = q.filter(KnowledgeArticle.category == category)
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(KnowledgeArticle.title.ilike(like) | KnowledgeArticle.content.ilike(like))
    rows = q.order_by(KnowledgeArticle.category.asc(), KnowledgeArticle.title.asc()).all()
    return [KnowledgeArticleOut.model_validate(r).model_dump() for r in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_article(
    payload: KnowledgeArticleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    if db.query(KnowledgeArticle).filter_by(article_id=payload.article_id).first():
        raise HTTPException(status_code=409, detail="Article ID already exists")
    art = KnowledgeArticle(
        article_id=payload.article_id,
        title=payload.title.strip(),
        category=payload.category.strip().lower(),
        content=payload.content.strip(),
        version=payload.version,
        is_active=True,
    )
    db.add(art)
    db.flush()
    write_audit_event(
        "kb_article_created",
        art.article_id,
        {"title": art.title, "category": art.category},
        db=db,
        entity_type="knowledge",
        actor_user_id=current_user.id,
        actor_type="user",
        outcome="ok",
    )
    db.commit()
    db.refresh(art)
    _reindex_from_db(db)
    return KnowledgeArticleOut.model_validate(art).model_dump()


@router.put("/{article_id}")
def update_article(
    article_id: str,
    payload: KnowledgeArticleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    art = db.query(KnowledgeArticle).filter_by(article_id=article_id).first()
    if not art and article_id.isdigit():
        art = db.get(KnowledgeArticle, int(article_id))
    if not art:
        raise HTTPException(status_code=404, detail="Knowledge article not found")

    if payload.title is not None:
        art.title = payload.title.strip()
    if payload.category is not None:
        art.category = payload.category.strip().lower()
    if payload.content is not None:
        art.content = payload.content.strip()
    if payload.version is not None:
        art.version = payload.version
    if payload.is_active is not None:
        art.is_active = payload.is_active

    write_audit_event(
        "kb_article_updated",
        art.article_id,
        {"title": art.title, "version": art.version},
        db=db,
        entity_type="knowledge",
        actor_user_id=current_user.id,
        actor_type="user",
        outcome="ok",
    )
    db.commit()
    db.refresh(art)
    _reindex_from_db(db)
    return KnowledgeArticleOut.model_validate(art).model_dump()


@router.delete("/{article_id}")
def delete_article(
    article_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    art = db.query(KnowledgeArticle).filter_by(article_id=article_id).first()
    if not art and article_id.isdigit():
        art = db.get(KnowledgeArticle, int(article_id))
    if not art:
        raise HTTPException(status_code=404, detail="Knowledge article not found")
    art.is_active = False
    write_audit_event(
        "kb_article_deleted",
        art.article_id,
        {},
        db=db,
        entity_type="knowledge",
        actor_user_id=current_user.id,
        actor_type="user",
        outcome="ok",
    )
    db.commit()
    _reindex_from_db(db)
    return {"ok": True, "article_id": art.article_id, "deleted": True}


@router.post("/search")
def search_articles(
    payload: KnowledgeSearchRequest,
    current_user: User = Depends(get_current_user),
):
    engine = get_kb_engine()
    try:
        results = engine.search(payload.query, k=payload.k)
    except KBServiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    return {
        "query": payload.query,
        "mode": engine.mode,
        "model": engine.embedding_model,
        "results": results,
    }
