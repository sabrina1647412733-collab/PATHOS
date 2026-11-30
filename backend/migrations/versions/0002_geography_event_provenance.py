"""Retain imported geography and official report provenance."""
from alembic import op
import sqlalchemy as sa
revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    for table, column in [('countries', 'geography_provenance'), ('regions', 'geography_provenance'), ('outbreak_events', 'provenance')]:
        op.add_column(table, sa.Column(column, sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")))


def downgrade():
    for table, column in [('outbreak_events', 'provenance'), ('regions', 'geography_provenance'), ('countries', 'geography_provenance')]:
        op.drop_column(table, column)
