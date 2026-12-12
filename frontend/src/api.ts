export type Role = 'user' | 'moderator' | 'admin';

export type User = {
    id: number;
    login: string;
    role: Role;
    permissions: string[];
};

export type Category = {
    id: string;
    title: string;
    description: string;
};

export type Topic = {
    id: number;
    title: string;
    category: string;
    author: string;
    author_id: number;
    created_at: string;
    replies: number;
};

export type Message = {
    id: number;
    author: string;
    author_id: number;
    role: Role;
    body: string;
    created_at: string;
    edited_at: string | null;
    first: boolean;
};

export type Detail = Topic & {
    messages: Message[];
};

const roleNames: Record<Role, string> = {
    admin: 'Администратор',
    moderator: 'Модератор',
    user: 'Пользователь',
};

export const roleName = (role: Role) => roleNames[role];

export async function api<T>(url: string, method = 'GET', data?: unknown): Promise<T> {
    const response = await fetch('/api' + url, {
        method,
        credentials: 'same-origin',
        headers: data === undefined ? undefined : { 'Content-Type': 'application/json' },
        body: data === undefined ? undefined : JSON.stringify(data),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
        if (response.status === 401 && url !== '/login') {
            window.dispatchEvent(new Event('bora-logout'));
        }
        throw new Error(typeof result.detail === 'string' ? result.detail : 'Не удалось выполнить запрос');
    }
    return result as T;
}

export type Announcement = {
    id: number;
    title: string;
    body: string;
    created_at: string;
};

export type AuditEvent = {
    id: number;
    actor_login: string;
    actor_roles: Role[];
    action: 'message_deleted' | 'topic_deleted';
    target_id: number;
    topic_id: number;
    topic_title: string;
    target_author: string;
    created_at: string;
};

export type Stats = {
    users: number;
    topics: number;
    messages: number;
    categories: number;
    announcements: number;
    moderation_events: number;
    roles: Record<Role, number>;
};
