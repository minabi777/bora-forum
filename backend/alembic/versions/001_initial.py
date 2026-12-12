"""Initial schema of BORA forum."""
from alembic import op
import sqlalchemy as sa

revision = '001'
down_revision = None
branch_labels = None
depends_on = None


INITIAL = [
    ('bts','BTS','Группа, участники и история'),
    ('news','Последние новости','Сплетни, события и обновления'),
    ('music','Музыка','Альбомы, песни и клипы'),
    ('solo','Сольное творчество','Индивидуальные проекты участников'),
    ('life','Личная жизнь','Интервью, увлечения и публичные события из жизни участников'),
    ('concerts','Концерты','Туры, выступления и впечатления'),
    ('army','ARMY','Знакомства и общение'),
    ('art','Творчество','Фан-арты, фанфики и теории'),
]


def upgrade():
    op.create_table(
        'roles',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(32), nullable=False, unique=True),
    )
    op.create_table(
        'permissions',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(64), nullable=False, unique=True),
    )
    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('login', sa.String(32), nullable=False),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('role_id', sa.Integer(), sa.ForeignKey('roles.id', name='fk_users_role'), nullable=False),
    )
    op.create_index('ix_users_login', 'users', ['login'], unique=True)

    op.create_table(
        'role_permissions',
        sa.Column('role_id', sa.Integer(), sa.ForeignKey('roles.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('permission_id', sa.Integer(), sa.ForeignKey('permissions.id', ondelete='CASCADE'), primary_key=True),
    )

    categories = op.create_table(
        'categories',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('title', sa.String(80), nullable=False, unique=True),
        sa.Column('description', sa.String(300), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
    )
    op.bulk_insert(categories, [
        dict(id=key, title=title, description=description, position=position)
        for position, (key, title, description) in enumerate(INITIAL, 1)
    ])

    op.create_table(
        'topics',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('title', sa.String(150), nullable=False),
        sa.Column('category', sa.String(32), sa.ForeignKey('categories.id', name='fk_topics_category', ondelete='RESTRICT'), nullable=False),
        sa.Column('author_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_topics_category', 'topics', ['category'])

    op.create_table(
        'messages',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('topic_id', sa.Integer(), sa.ForeignKey('topics.id', ondelete='CASCADE'), nullable=False),
        sa.Column('author_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('edited_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_messages_topic_id', 'messages', ['topic_id'])

    op.create_table(
        'announcements',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('title', sa.String(150), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        'moderation_events',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('actor_login', sa.String(32), nullable=False),
        sa.Column('actor_roles', sa.String(100), nullable=False),
        sa.Column('action', sa.String(32), nullable=False),
        sa.Column('target_id', sa.Integer(), nullable=False),
        sa.Column('topic_id', sa.Integer(), nullable=False),
        sa.Column('topic_title', sa.String(150), nullable=False),
        sa.Column('target_author', sa.String(32), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade():
    op.drop_table('moderation_events')
    op.drop_table('announcements')
    op.drop_index('ix_messages_topic_id', table_name='messages')
    op.drop_table('messages')
    op.drop_index('ix_topics_category', table_name='topics')
    op.drop_table('topics')
    op.drop_table('categories')
    op.drop_table('role_permissions')
    op.drop_index('ix_users_login', table_name='users')
    op.drop_table('users')
    op.drop_table('permissions')
    op.drop_table('roles')