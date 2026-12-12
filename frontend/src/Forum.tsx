import { createContext, useContext, useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { api, roleName, type User, type Category, type Topic, type Announcement, type Detail, type Message } from './api';

// Общий контекст и вспомогательные функции

export type Session = {
    user: User | null;
    setUser: (u: User | null) => void;
    categories: Category[];
    setCategories: (v: Category[]) => void;
    navigate: (path: string) => void;
};

export const Context = createContext<Session>(null!);

export const useSession = () => useContext(Context);

export function errorText(e: unknown): string {
    return e instanceof Error ? e.message : 'Произошла ошибка';
}

export function date(s: string): string {
    return new Date(s).toLocaleString('ru-RU', {
        day: 'numeric',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
    });
}

// Общие компоненты

export function Link({ to, children, className = '' }: {
    to: string;
    children: ReactNode;
    className?: string
}) {
    const { navigate } = useSession();

    return (
        <a
            href={to}
            className={className}
            onClick={e => {
                if (e.button === 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey) {
                    e.preventDefault();
                    navigate(to);
                }
            }}
        >
            {children}
        </a>
    );
}

export function Alert({ error }: { error: string }) {
    return error ? <p className="error" role="alert">{error}</p> : null;
}

function Avatar({ login }: { login: string }) {
    return (
        <span className={'avatar tone-' + (login.charCodeAt(0) % 3)} aria-hidden="true">
            {login[0].toUpperCase()}
        </span>
    );
}

export function Restricted() {
    return (
        <main className="container form-page">
            <h1>Доступ ограничен</h1>
            <p>Войдите в аккаунт с необходимыми правами</p>
            <Link to="/" className="button">На главную</Link>
        </main>
    );
}

// Главная страница

export function Home() {
    const { user, categories } = useSession();
    const [filter, setFilter] = useState('');
    const [topics, setTopics] = useState<Topic[]>([]);
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(true);
    const [revision, refresh] = useState(0);
    const [announcements, setAnnouncements] = useState<Announcement[]>([]);

    useEffect(() => {
        api<Announcement[]>('/announcements').then(setAnnouncements).catch(e => setError(errorText(e)));
    }, []);

    useEffect(() => {
        let active = true;
        setLoading(true);
        setError('');
        api<Topic[]>('/topics' + (filter ? '?category=' + encodeURIComponent(filter) : '')).then(r => {
            if (active) {
                setTopics(r);
            }
        }).catch(e => {
            if (active) {
                setError(errorText(e));
            }
        }).finally(() => {
            if (active) {
                setLoading(false);
            }
        });
        return () => {
            active = false;
        };
    }, [filter, revision]);

    async function remove(id: number) {
        if (!window.confirm('Удалить тему и все сообщения?')) {
            return;
        }
        try {
            await api('/topics/' + id, 'DELETE');
            refresh(x => x + 1);
        } catch (e) {
            setError(errorText(e));
        }
    }

    return (
        <>
            <section className="hero">
                <div className="container hero-layout">
                    <div className="hero-content">
                        <p className="eyebrow">BTS FAN COMMUNITY</p>
                        <h1>Still with you</h1>
                        <p className="hero-description">
                            Неофициальный форум о BTS, музыке и жизни фандома
                        </p>
                        {!user && <Link to="/register" className="button">Присоединиться</Link>}
                    </div>
                    <img
                        className="hero-collage"
                        src="/images/bts-collage.webp"
                        alt="Коллаж с участниками BTS"
                        width={1018}
                        height={782}
                    />
                </div>
            </section>
            <main className="container home">
                {announcements.length > 0 && (
                    <section className="announcement-list">
                        <h2>Объявления администрации</h2>
                        {announcements.map(a => (
                            <article key={a.id} className="announcement">
                                <small>
                                    {date(a.created_at)}
                                </small>
                                <h3>{a.title}</h3>
                                <p>{a.body}</p>
                            </article>
                        ))}
                    </section>
                )}
                <section>
                    <h2>Категории</h2>
                    <div className="category-grid">
                        {categories.map((c, i) => (
                            <button
                                key={c.id}
                                className={'category ' + (filter === c.id ? 'selected' : '')}
                                aria-pressed={filter === c.id}
                                onClick={() => setFilter(filter === c.id ? '' : c.id)}
                            >
                                <small>
                                    {String(i + 1).padStart(2, '0')}
                                </small>
                                <strong>{c.title}</strong>
                                <span>{c.description}</span>
                            </button>
                        ))}
                    </div>
                </section>
                <section>
                    <div className="section-heading">
                        <h2>Последние обсуждения</h2>
                        {user?.permissions.includes('topic:create') && <Link to={'/topics/new' + (filter ? '?category=' + filter : '')} className="button">+ Добавить тему</Link>}
                    </div>
                    <div className="filters">
                        <button className={!filter ? 'active' : 'filter'} onClick={() => setFilter('')}>Все темы</button>
                        {categories.map(c => (
                            <button
                                key={c.id}
                                className={filter === c.id ? 'active' : 'filter'}
                                onClick={() => setFilter(c.id)}
                            >
                                {c.title}
                            </button>
                        ))}
                    </div>
                    <Alert error={error} />
                    <div className="topic-list">
                        <div className="list-header">
                            <span>Тема обсуждения</span>
                            <span>Ответы</span>
                            {user?.permissions.includes('topic:delete') && <span></span>}
                        </div>
                        {loading
                            ? <p className="empty">Загрузка...</p>
                            : topics.length === 0
                                ? <p className="empty">В этой категории пока нет тем</p>
                                : topics.map(t => (
                                    <div className="topic-row" key={t.id}>
                                        <Link to={'/topics/' + t.id} className="topic-link">
                                            <Avatar login={t.author} />
                                            <div>
                                                <strong>{t.title}</strong>
                                                <small>{t.author} · {categories.find(c => c.id === t.category)?.title || t.category}</small>
                                            </div>
                                        </Link>
                                        <span className="reply-count">{t.replies}</span>
                                        {user?.permissions.includes('topic:delete') && (
                                            <button
                                                className="text-button danger"
                                                aria-label={'Удалить тему ' + t.title}
                                                onClick={() => remove(t.id)}
                                            >
                                                Удалить
                                            </button>
                                        )}
                                    </div>
                                ))}
                    </div>
                </section>
                {!user && (
                    <section className="join">
                        <h2>Присоединяйся к обсуждениям</h2>
                        <p>Создай аккаунт, чтобы делиться своим мнением и общаться с другими ARMY</p>
                        <Link to="/register" className="button">Зарегистрироваться</Link>
                    </section>
                )}
            </main>
        </>
    );
}

// Создание темы

export function NewTopic() {
    const { categories, user, navigate } = useSession();
    const [title, setTitle] = useState('');
    const [category, setCategory] = useState(new URLSearchParams(location.search).get('category') || '');
    const [body, setBody] = useState('');
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);

    async function submit(e: FormEvent) {
        e.preventDefault();
        setBusy(true);
        setError('');
        try {
            const t = await api<{ id: number }>('/topics', 'POST', { title, category, body });
            navigate('/topics/' + t.id);
        } catch (e) {
            setError(errorText(e));
        } finally {
            setBusy(false);
        }
    }

    if (!user?.permissions.includes('topic:create')) {
        return <Restricted />;
    }

    return (
        <main className="container form-page">
            <Link to="/" className="back">← Все обсуждения</Link>
            <div className="form-card wide">
                <h1>Добавить тему</h1>
                <form onSubmit={submit}>
                    <label>
                        Название темы
                        <input
                            required
                            minLength={3}
                            maxLength={150}
                            value={title}
                            onChange={e => setTitle(e.target.value)}
                        />
                    </label>
                    <label>
                        Категория
                        <select
                            required
                            value={category}
                            onChange={e => setCategory(e.target.value)}
                        >
                            <option value="">Выберите категорию</option>
                            {categories.map(c => <option key={c.id} value={c.id}>{c.title}</option>)}
                        </select>
                    </label>
                    <label>
                        Сообщение
                        <textarea
                            required
                            maxLength={5000}
                            rows={7}
                            value={body}
                            onChange={e => setBody(e.target.value)}
                        />
                    </label>
                    <Alert error={error} />
                    <button disabled={busy}>
                        {busy ? 'Публикация...' : 'Опубликовать тему'}
                    </button>
                </form>
            </div>
        </main>
    );
}

// Страница обсуждения

export function TopicPage({ id }: { id: string }) {
    const { user, categories, navigate } = useSession();
    const [topic, setTopic] = useState<Detail | null>(null);
    const [error, setError] = useState('');
    const [body, setBody] = useState('');
    const [editing, setEditing] = useState<number | null>(null);
    const [editBody, setEditBody] = useState('');
    const [busy, setBusy] = useState(false);

    async function load() {
        setTopic(await api<Detail>('/topics/' + id));
    }

    useEffect(() => {
        let active = true;
        api<Detail>('/topics/' + id).then(x => {
            if (active) {
                setTopic(x);
            }
        }).catch(e => {
            if (active) {
                setError(errorText(e));
            }
        });
        return () => {
            active = false;
        };
    }, [id]);

    async function act(fn: () => Promise<unknown>, after?: () => void) {
        setBusy(true);
        setError('');
        try {
            await fn();
            after?.();
            await load();
        } catch (e) {
            setError(errorText(e));
        } finally {
            setBusy(false);
        }
    }

    function allowed(m: Message, action: string): boolean {
        if (!user) {
            return false;
        }

        if (action === 'delete' && user.permissions.includes('message:delete_any')) {
            return true;
        }

        return m.author_id === user.id &&
            user.permissions.includes('message:' + action + '_own');
    }

    return (
        <main className="container detail-page">
            <Link to="/" className="back">← Все обсуждения</Link>
            <Alert error={error} />
            {topic
                ? (
                    <>
                        <div className="detail-heading">
                            <small>{categories.find(c => c.id === topic.category)?.title}</small>
                            <h1>{topic.title}</h1>
                            <div className="meta">Автор: {topic.author} · Ответов: {topic.replies}</div>
                            {user?.permissions.includes('topic:delete') && (
                                <button
                                    className="text-button danger"
                                    onClick={async () => {
                                        if (!confirm('Удалить тему целиком?')) {
                                            return;
                                        }
                                        try {
                                            await api('/topics/' + id, 'DELETE');
                                            navigate('/');
                                        } catch (e) {
                                            setError(errorText(e));
                                        }
                                    }}
                                >
                                    Удалить тему
                                </button>
                            )}
                        </div>
                        <div className="messages">
                            {topic.messages.map(m => (
                                <article className="message" key={m.id}>
                                    <div className="message-head">
                                        <Avatar login={m.author} />
                                        <div className="identity">
                                            <strong>{m.author}</strong>
                                            <small>
                                                {roleName(m.role)}
                                            </small>
                                        </div>
                                        <time>
                                            {date(m.created_at)}
                                            {m.edited_at ? ' · изменено' : ''}
                                        </time>
                                    </div>
                                    {editing === m.id
                                        ? (
                                            <form
                                                onSubmit={e => {
                                                    e.preventDefault();
                                                    void act(() => api('/messages/' + m.id, 'PUT', { body: editBody }), () => setEditing(null));
                                                }}
                                            >
                                                <textarea
                                                    rows={4}
                                                    required
                                                    maxLength={5000}
                                                    value={editBody}
                                                    onChange={e => setEditBody(e.target.value)}
                                                />
                                                <div className="message-actions">
                                                    <button
                                                        type="button"
                                                        className="outline"
                                                        onClick={() => setEditing(null)}
                                                    >
                                                        Отмена
                                                    </button>
                                                    <button disabled={busy}>Сохранить</button>
                                                </div>
                                            </form>
                                        )
                                        : (
                                            <>
                                                <p className="message-body">{m.body}</p>
                                                <div className="message-actions">
                                                    {allowed(m, 'edit') && (
                                                        <button className="text-button" onClick={() => {
                                                            setEditing(m.id);
                                                            setEditBody(m.body);
                                                        }}>Редактировать</button>
                                                    )}
                                                    {!m.first && allowed(m, 'delete') && (
                                                        <button
                                                            className="text-button danger"
                                                            disabled={busy}
                                                            onClick={() => {
                                                                if (confirm('Удалить сообщение?')) {
                                                                    void act(() => api('/messages/' + m.id, 'DELETE'));
                                                                }
                                                            }}
                                                        >
                                                            Удалить
                                                        </button>
                                                    )}
                                                </div>
                                            </>
                                        )}
                                </article>
                            ))}
                        </div>
                        {user?.permissions.includes('message:create')
                            ? (
                                <form
                                    className="reply-form"
                                    onSubmit={e => {
                                        e.preventDefault();
                                        void act(() => api('/topics/' + id + '/messages', 'POST', { body }), () => setBody(''));
                                    }}
                                >
                                    <label>
                                        Ваш ответ
                                        <textarea
                                            placeholder="Напишите сообщение..."
                                            required
                                            rows={4}
                                            maxLength={5000}
                                            value={body}
                                            onChange={e => setBody(e.target.value)}
                                        />
                                    </label>
                                    <div className="message-actions">
                                        <button disabled={busy}>Отправить</button>
                                    </div>
                                </form>
                            )
                            : (
                                <div className="join">
                                    <p>Войдите или зарегистрируйтесь, чтобы участвовать в обсуждении</p>
                                    <Link to="/login" className="button">Войти</Link>
                                </div>
                            )}
                    </>
                )
                : !error ? <p>Загрузка...</p> : null}
        </main>
    );
}
