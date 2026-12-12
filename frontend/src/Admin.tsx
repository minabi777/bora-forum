import { useEffect, useState } from 'react';
import { api, roleName, type User, type Role, type Category, type Announcement, type AuditEvent, type Stats } from './api';
import { useSession, errorText, date, Link, Alert, Restricted } from './Forum';

// Панель администратора

type AdminTab = 'users' | 'categories' | 'announcements' | 'audit' | 'stats';

export function Admin() {
    const { user } = useSession();
    const [tab, setTab] = useState<AdminTab>('users');

    if (!user?.permissions.includes('user:read')) {
        return <Restricted />;
    }
    const tabs: {
        id: AdminTab;
        name: string;
        permission: string;
    }[] = [
        { id: 'users', name: 'Пользователи', permission: 'user:read' },
        { id: 'categories', name: 'Категории', permission: 'category:manage' },
        { id: 'announcements', name: 'Объявления', permission: 'announcement:manage' },
        { id: 'audit', name: 'Журнал действий', permission: 'audit:read' },
        { id: 'stats', name: 'Статистика', permission: 'stats:read' }
    ];

    function renderTab() {
        switch (tab) {
            case 'users':
                return <AdminUsers />;
            case 'categories':
                return <AdminCategories />;
            case 'announcements':
                return <AdminAnnouncements />;
            case 'audit':
                return <AdminAudit />;
            case 'stats':
                return <AdminStats />;
        }
    }

    return (
        <main className="container admin-page">
            <Link to="/" className="back">← На главную</Link>
            <h1>Панель администратора</h1>
            <nav className="admin-tabs" aria-label="Разделы панели">
                {tabs.filter(t => user.permissions.includes(t.permission)).map(t => (
                    <button
                        key={t.id}
                        className={tab === t.id ? '' : 'outline'}
                        aria-pressed={tab === t.id}
                        onClick={() => setTab(t.id)}
                    >
                        {t.name}
                    </button>
                ))}
            </nav>
            {renderTab()}
        </main>
    );
}

// Управление пользователями

function AdminUsers() {
    const { user } = useSession();
    const [users, setUsers] = useState<User[]>([]);
    const [drafts, setDrafts] = useState<Record<number, Role>>({});
    const [error, setError] = useState('');
    const [status, setStatus] = useState('');
    const [busy, setBusy] = useState(false);

    useEffect(() => {
        if (user?.permissions.includes('user:read')) {
            api<User[]>('/users').then(setUsers).catch(e => setError(errorText(e)));
        }
    }, [user?.id]);

    if (!user?.permissions.includes('user:read')) {
        return <Restricted />;
    }

    async function save(u: User) {
        setError('');
        setStatus('');
        setBusy(true);
        try {
            const x = await api<User>('/users/' + u.id + '/role', 'PUT', { role: drafts[u.id] || u.role });
            setUsers(a => a.map(v => v.id === x.id ? x : v));
            setStatus('Роль пользователя ' + x.login + ' сохранена');
        } catch (e) {
            setError(errorText(e));
        } finally {
            setBusy(false);
        }
    }

    return (
        <section className="admin-panel">
            <h2>Пользователи</h2>
            <div className="stats">
                {(['user', 'moderator', 'admin'] as Role[]).map((r, i) => (
                    <div key={r}>
                        <small>{['Пользователи', 'Модераторы', 'Администраторы'][i]}</small>
                        <strong>{users.filter(u => u.role === r).length}</strong>
                    </div>
                ))}
            </div>
            <Alert error={error} />
            {status && <p role="status" className="success">{status}</p>}
            <div className="admin-table">
                <table>
                    <thead>
                        <tr>
                            <th>Логин</th>
                            <th>Роль</th>
                            <th>Действие</th>
                        </tr>
                    </thead>
                    <tbody>
                        {users.map(u => (
                            <tr key={u.id}>
                                <td>{u.login}</td>
                                <td>
                                    <select
                                        aria-label={'Роль ' + u.login}
                                        disabled={u.id === user.id}
                                        value={drafts[u.id] || u.role}
                                        onChange={e => setDrafts(d => ({ ...d, [u.id]: e.target.value as Role }))}
                                    >
                                        <option value="user">user</option>
                                        <option value="moderator">moderator</option>
                                        <option value="admin">admin</option>
                                    </select>
                                </td>
                                <td>
                                    {u.id === user.id
                                        ? <small>Ваш аккаунт</small>
                                        : (
                                            <button
                                                className="text-button"
                                                disabled={busy || (drafts[u.id] || u.role) === u.role}
                                                onClick={() => save(u)}
                                            >
                                                Сохранить
                                            </button>
                                        )}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </section>
    );
}

// Управление категориями

function AdminCategories() {
    const { categories, setCategories } = useSession();
    const [editing, setEditing] = useState<string | null>(null);
    const [title, setTitle] = useState('');
    const [description, setDescription] = useState('');
    const [error, setError] = useState('');
    const [status, setStatus] = useState('');
    const [busy, setBusy] = useState(false);

    function reset() {
        setEditing(null);
        setTitle('');
        setDescription('');
    }

    async function act(fn: () => Promise<unknown>) {
        setBusy(true);
        setError('');
        setStatus('');
        try {
            await fn();
            setCategories(await api<Category[]>('/categories'));
            reset();
            setStatus('Изменения сохранены');
        } catch (e) {
            setError(errorText(e));
        } finally {
            setBusy(false);
        }
    }

    return (
        <section className="admin-panel">
            <h2>Категории</h2>
            <p className="meta">Категорию с обсуждениями нельзя удалить. Сначала удалите её темы, если они больше не нужны.</p>
            <Alert error={error} />
            {status && <p className="success" role="status">{status}</p>}
            <form
                className="admin-editor"
                onSubmit={e => {
                    e.preventDefault();
                    void act(() => api('/categories' + (editing ? '/' + editing : ''), editing ? 'PUT' : 'POST', { title, description }));
                }}
            >
                <h3>
                    {editing ? 'Редактировать категорию' : 'Добавить категорию'}
                </h3>
                <label>
                    Название
                    <input
                        required
                        maxLength={80}
                        value={title}
                        onChange={e => setTitle(e.target.value)}
                    />
                </label>
                <label>
                    Описание
                    <input
                        required
                        maxLength={300}
                        value={description}
                        onChange={e => setDescription(e.target.value)}
                    />
                </label>
                <div className="admin-actions">
                    <button disabled={busy}>
                        {editing ? 'Сохранить' : 'Добавить категорию'}
                    </button>
                    {editing && (
                        <button
                            type="button"
                            className="outline"
                            disabled={busy}
                            onClick={reset}
                        >
                            Отмена
                        </button>
                    )}
                </div>
            </form>
            <div className="admin-table">
                <table>
                    <thead>
                        <tr>
                            <th>Название</th>
                            <th>Описание</th>
                            <th>Действия</th>
                        </tr>
                    </thead>
                    <tbody>
                        {categories.map(c => (
                            <tr key={c.id}>
                                <td>{c.title}</td>
                                <td>{c.description}</td>
                                <td>
                                    <div className="admin-actions">
                                        <button
                                            className="text-button"
                                            disabled={busy}
                                            onClick={() => {
                                                setEditing(c.id);
                                                setTitle(c.title);
                                                setDescription(c.description);
                                                setError('');
                                                setStatus('');
                                            }}
                                        >
                                            Редактировать
                                        </button>
                                        <button
                                            className="text-button danger"
                                            disabled={busy}
                                            onClick={() => {
                                                if (confirm('Удалить категорию «' + c.title + '»?')) {
                                                    void act(() => api('/categories/' + c.id, 'DELETE'));
                                                }
                                            }}
                                        >
                                            Удалить
                                        </button>
                                    </div>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </section>
    );
}

// Объявления

function AdminAnnouncements() {
    const [items, setItems] = useState<Announcement[]>([]);
    const [editing, setEditing] = useState<number | null>(null);
    const [title, setTitle] = useState('');
    const [body, setBody] = useState('');
    const [error, setError] = useState('');
    const [status, setStatus] = useState('');
    const [busy, setBusy] = useState(false);

    useEffect(() => {
        api<Announcement[]>('/announcements').then(setItems).catch(e => setError(errorText(e)));
    }, []);

    function reset() {
        setEditing(null);
        setTitle('');
        setBody('');
    }

    async function act(fn: () => Promise<unknown>) {
        setBusy(true);
        setError('');
        setStatus('');
        try {
            await fn();
            setItems(await api<Announcement[]>('/announcements'));
            reset();
            setStatus('Изменения сохранены');
        } catch (e) {
            setError(errorText(e));
        } finally {
            setBusy(false);
        }
    }

    return (
        <section className="admin-panel">
            <h2>Объявления</h2>
            <p className="meta">Опубликованные объявления видны всем посетителям на главной странице.</p>
            <Alert error={error} />
            {status && <p className="success" role="status">{status}</p>}
            <form
                className="admin-editor"
                onSubmit={e => {
                    e.preventDefault();
                    void act(() => api('/announcements' + (editing !== null ? '/' + editing : ''), editing !== null ? 'PUT' : 'POST', { title, body }));
                }}
            >
                <h3>
                    {editing !== null ? 'Редактировать объявление' : 'Новое объявление'}
                </h3>
                <label>
                    Заголовок
                    <input
                        required
                        maxLength={150}
                        value={title}
                        onChange={e => setTitle(e.target.value)}
                    />
                </label>
                <label>
                    Текст
                    <textarea
                        required
                        maxLength={5000}
                        rows={4}
                        value={body}
                        onChange={e => setBody(e.target.value)}
                    />
                </label>
                <div className="admin-actions">
                    <button disabled={busy}>
                        {editing !== null ? 'Сохранить' : 'Опубликовать'}
                    </button>
                    {editing !== null && (
                        <button
                            type="button"
                            className="outline"
                            disabled={busy}
                            onClick={reset}
                        >
                            Отмена
                        </button>
                    )}
                </div>
            </form>
            {items.length === 0
                ? <p className="meta">Объявлений пока нет</p>
                : items.map(a => (
                    <article className="announcement" key={a.id}>
                        <small>
                            {date(a.created_at)}
                        </small>
                        <h3>{a.title}</h3>
                        <p>{a.body}</p>
                        <div className="admin-actions">
                            <button
                                className="text-button"
                                disabled={busy}
                                onClick={() => {
                                    setEditing(a.id);
                                    setTitle(a.title);
                                    setBody(a.body);
                                    setError('');
                                    setStatus('');
                                }}
                            >
                                Редактировать
                            </button>
                            <button
                                className="text-button danger"
                                disabled={busy}
                                onClick={() => {
                                    if (confirm('Удалить объявление?')) {
                                        void act(() => api('/announcements/' + a.id, 'DELETE'));
                                    }
                                }}
                            >
                                Удалить
                            </button>
                        </div>
                    </article>
                ))}
        </section>
    );
}

// Журнал действий

function AdminAudit() {
    const [items, setItems] = useState<AuditEvent[] | null>(null);
    const [error, setError] = useState('');

    useEffect(() => {
        api<AuditEvent[]>('/audit').then(setItems).catch(e => setError(errorText(e)));
    }, []);

    return (
        <section className="admin-panel">
            <h2>Журнал действий</h2>
            <p className="meta">Удаления сообщений и тем модераторами. Записи сохраняются даже после удаления обсуждения.</p>
            <Alert error={error} />
            {items === null
                ? !error && <p>Загрузка...</p>
                : items.length === 0
                    ? <p className="meta">Действий пока нет</p>
                    : (
                        <div className="admin-table">
                            <table>
                                <thead>
                                    <tr>
                                        <th>Дата и время</th>
                                        <th>Кто</th>
                                        <th>Действие</th>
                                        <th>Объект</th>
                                        <th>Автор</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {items.map(a => (
                                        <tr key={a.id}>
                                            <td>
                                                {date(a.created_at)}
                                            </td>
                                            <td>
                                                {a.actor_login}
                                                <br />
                                                <small>
                                                    {a.actor_roles.map(roleName).join(', ')}
                                                </small>
                                            </td>
                                            <td>
                                                {a.action === 'topic_deleted' ? 'Удаление темы' : 'Удаление ответа'}
                                            </td>
                                            <td>
                                                {a.topic_title}
                                                <br />
                                                <small>#{a.target_id} · тема #{a.topic_id}</small>
                                            </td>
                                            <td>{a.target_author}</td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    )}
        </section>
    );
}

// Статистика

function AdminStats() {
    const [stats, setStats] = useState<Stats | null>(null);
    const [error, setError] = useState('');

    useEffect(() => {
        api<Stats>('/stats').then(setStats).catch(e => setError(errorText(e)));
    }, []);

    return (
        <section className="admin-panel">
            <h2>Статистика</h2>
            <Alert error={error} />
            {stats
                ? (
                    <>
                        <div className="stats">
                            {[
                                ['Аккаунты', stats.users],
                                ['Темы', stats.topics],
                                ['Сообщения', stats.messages],
                                ['Категории', stats.categories],
                                ['Объявления', stats.announcements],
                                ['Действия модерации', stats.moderation_events]
                            ].map(([label, n]) => (
                                <div key={label}>
                                    <small>{label}</small>
                                    <strong>{n}</strong>
                                </div>
                            ))}
                        </div>
                        <h2>Распределение по ролям</h2>
                        <div className="stats">
                            {(['user', 'moderator', 'admin'] as Role[]).map(r => (
                                <div key={r}>
                                    <small>
                                        {roleName(r)}
                                    </small>
                                    <strong>
                                        {stats.roles[r] || 0}
                                    </strong>
                                </div>
                            ))}
                        </div>
                    </>
                )
                : !error && <p>Загрузка...</p>}
        </section>
    );
}
