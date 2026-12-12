import { useState, useEffect, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import { api, roleName, type Category, type User } from './api';
import { Context, useSession, errorText, Link, Alert, Home, NewTopic, TopicPage } from './Forum';
import { Admin } from './Admin';
import './style.css';

// Шапка и подвал

function Header() {
    const { user, setUser, navigate } = useSession();

    async function logout() {
        try {
            await api('/logout', 'POST');
            setUser(null);
            navigate('/');
        } catch (e) {
            window.alert(errorText(e));
        }
    }

    return (
        <header>
            <div className="header-inner">
                <Link to="/" className="logo">bora.</Link>
                <div className="header-actions">
                    {user
                        ? (
                            <>
                                <div className="identity">
                                    {user.permissions.includes('user:read')
                                        ? <Link to="/admin" className="admin-login">{user.login}</Link>
                                        : <strong>{user.login}</strong>}
                                    <small>
                                        {roleName(user.role)}
                                    </small>
                                </div>
                                <button onClick={logout}>Выйти</button>
                            </>
                        )
                        : (
                            <>
                                <Link to="/login" className="button outline">Войти</Link>
                                <Link to="/register" className="button">Регистрация</Link>
                            </>
                        )}
                </div>
            </div>
        </header>
    );
}

function Footer() {
    return (
        <footer>
            <div className="container footer-inner">
                <Link to="/" className="logo">bora.</Link>
                <span>Made by ARMY, for ARMY</span>
            </div>
        </footer>
    );
}

// Вход и регистрация

function Auth({ register }: { register: boolean }) {
    const { setUser, navigate } = useSession();
    const [login, setLogin] = useState('');
    const [password, setPassword] = useState('');
    const [error, setError] = useState('');
    const [success, setSuccess] = useState(false);
    const [busy, setBusy] = useState(false);

    async function submit(e: FormEvent) {
        e.preventDefault();
        setError('');
        setBusy(true);
        try {
            if (register) {
                await api('/register', 'POST', { login, password });
                setSuccess(true);
                setPassword('');
            } else {
                setUser(await api<User>('/login', 'POST', { login, password }));
                navigate('/');
            }
        } catch (e) {
            setError(errorText(e));
        } finally {
            setBusy(false);
        }
    }

    return (
        <main className="container form-page">
            <Link to="/" className="back">← На главную</Link>
            <div className="form-card">
                <h1>
                    {register ? 'Регистрация' : 'Вход'}
                </h1>
                {success
                    ? (
                        <>
                            <p className="success" role="status">Аккаунт успешно создан. Теперь можно войти</p>
                            <Link to="/login" className="button">Войти</Link>
                        </>
                    )
                    : (
                        <form onSubmit={submit}>
                            <label>
                                Логин
                                <input
                                    value={login}
                                    onChange={e => setLogin(e.target.value)}
                                    autoComplete="username"
                                    required
                                    minLength={3}
                                    maxLength={32}
                                />
                            </label>
                            {register && <small>3–32 символа: латинские буквы, цифры, точка, дефис, подчёркивание</small>}
                            <label>
                                Пароль
                                <input
                                    type="password"
                                    value={password}
                                    onChange={e => setPassword(e.target.value)}
                                    autoComplete={register ? 'new-password' : 'current-password'}
                                    required
                                    maxLength={256}
                                />
                            </label>
                            {register && <small>От 8 символов, заглавная и строчная буквы, цифра и спецсимвол</small>}
                            <Alert error={error} />
                            <button disabled={busy}>
                                {busy ? 'Подождите...' : register ? 'Зарегистрироваться' : 'Войти'}
                            </button>
                        </form>
                    )}
                <p className="form-note">
                    {register
                        ? <>Уже есть аккаунт? <Link to="/login">Войти</Link></>
                        : <>Нет аккаунта? <Link to="/register">Зарегистрироваться</Link></>}
                </p>
            </div>
        </main>
    );
}

// Маршрутизация и общее состояние приложения

function App() {
    const [path, setPath] = useState(location.pathname + location.search);
    const [user, setUser] = useState<User | null>(null);
    const [categories, setCategories] = useState<Category[]>([]);
    const [ready, setReady] = useState(false);
    const [error, setError] = useState('');

    function navigate(to: string) {
        history.pushState(null, '', to);
        setPath(to);
        window.scrollTo(0, 0);
    }

    useEffect(() => {
        const pop = () => setPath(location.pathname + location.search);
        const logout = () => setUser(null);
        window.addEventListener('popstate', pop);
        window.addEventListener('bora-logout', logout);
        const loadCategories = api<Category[]>('/categories')
            .then(setCategories)
            .catch(e => setError(errorText(e)));

        Promise.all([
            loadCategories,
            api<User>('/me').then(setUser).catch(() => setUser(null)),
        ]).finally(() => setReady(true));
        return () => {
            window.removeEventListener('popstate', pop);
            window.removeEventListener('bora-logout', logout);
        };
    }, []);
    // Fetch current permissions after navigation (server is authoritative on every mutation).

    useEffect(() => {
        if (ready) {
            api<User>('/me').then(setUser).catch(() => { });
        }
    }, [path, ready]);
    const route = path.split('?')[0];
    const match = route.match(/^\/topics\/(\d+)$/);

    function renderPage() {
        if (!ready) {
            return <main className="container form-page">Загрузка...</main>;
        }

        switch (route) {
            case '/':
                return <Home />;
            case '/register':
                return <Auth key="register" register />;
            case '/login':
                return <Auth key="login" register={false} />;
            case '/topics/new':
                return <NewTopic />;
            case '/admin':
                return <Admin />;
            default:
                if (match) {
                    return <TopicPage key={match[1]} id={match[1]} />;
                }
                return (
                    <main className="container form-page">
                        <h1>Страница не найдена</h1>
                        <Link to="/">На главную</Link>
                    </main>
                );
        }
    }

    return (
        <Context.Provider value={{ user, setUser, categories, setCategories, navigate }}>
            <Header />
            {error && (
                <div className="container">
                    <Alert error={error} />
                </div>
            )}
            {renderPage()}
            <Footer />
        </Context.Provider>
    );
}

createRoot(document.getElementById('root')!).render(<App />);
