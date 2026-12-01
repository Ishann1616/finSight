"""Store statement transaction dates as PostgreSQL dates."""

import sqlalchemy as sa
from alembic import op

revision = "0b8fd9f7fa50"
down_revision = "5266472ac20f"
branch_labels = None
depends_on = None


def upgrade():
    # Invalid dates abort the migration rather than silently changing stored data.
    op.alter_column(
        "transactions",
        "date",
        existing_type=sa.String(),
        type_=sa.Date(),
        existing_nullable=False,
        postgresql_using="""
            CASE WHEN date ~ '^[0-9]{1,2}[A-Za-z]{3},[0-9]{4}$' THEN
                make_date(
                    right(date, 4)::integer,
                    array_position(
                        ARRAY['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec'],
                        lower(substring(date from '[A-Za-z]{3}'))
                    ),
                    substring(date from '^[0-9]{1,2}')::integer
                )
            END
        """,
    )


def downgrade():
    op.alter_column(
        "transactions",
        "date",
        existing_type=sa.Date(),
        type_=sa.String(),
        existing_nullable=False,
        postgresql_using="to_char(date, 'DDMon,YYYY')",
    )
