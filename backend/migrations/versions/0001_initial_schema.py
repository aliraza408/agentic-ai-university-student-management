"""initial schema

Revision ID: 0001
Revises: 
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('roles',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=30), nullable=False),
    sa.CheckConstraint("name IN ('student', 'teacher', 'hod', 'finance_officer', 'admin')", name=op.f('ck_roles_name_allowed')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_roles')),
    sa.UniqueConstraint('name', name=op.f('uq_roles_name'))
    )
    op.create_table('semesters',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('academic_year', sa.String(length=9), nullable=False),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=False),
    sa.CheckConstraint('end_date > start_date', name=op.f('ck_semesters_dates_ordered')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_semesters')),
    sa.UniqueConstraint('name', name=op.f('uq_semesters_name'))
    )
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('full_name', sa.String(length=150), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role_id', sa.Integer(), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], name=op.f('fk_users_role_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users'))
    )
    op.create_index(op.f('ix_users_role_id'), 'users', ['role_id'], unique=False)
    op.create_index('uq_users_email_lower', 'users', [sa.literal_column('lower(email)')], unique=True)
    op.create_table('audit_logs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('actor_id', sa.Integer(), nullable=False),
    sa.Column('action', sa.String(length=60), nullable=False),
    sa.Column('entity_type', sa.String(length=40), nullable=False),
    sa.Column('entity_id', sa.Integer(), nullable=False),
    sa.Column('old_values', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('new_values', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['actor_id'], ['users.id'], name=op.f('fk_audit_logs_actor_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_logs'))
    )
    op.create_index(op.f('ix_audit_logs_actor_id'), 'audit_logs', ['actor_id'], unique=False)
    op.create_index(op.f('ix_audit_logs_entity_type_entity_id'), 'audit_logs', ['entity_type', 'entity_id'], unique=False)
    op.create_table('chat_sessions',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('title', sa.String(length=150), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_chat_sessions_user_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_chat_sessions'))
    )
    op.create_index(op.f('ix_chat_sessions_user_id'), 'chat_sessions', ['user_id'], unique=False)
    op.create_table('departments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('code', sa.String(length=10), nullable=False),
    sa.Column('hod_user_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['hod_user_id'], ['users.id'], name=op.f('fk_departments_hod_user_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_departments')),
    sa.UniqueConstraint('code', name=op.f('uq_departments_code')),
    sa.UniqueConstraint('hod_user_id', name=op.f('uq_departments_hod_user_id')),
    sa.UniqueConstraint('name', name=op.f('uq_departments_name'))
    )
    op.create_table('courses',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('course_code', sa.String(length=20), nullable=False),
    sa.Column('course_name', sa.String(length=150), nullable=False),
    sa.Column('department_id', sa.Integer(), nullable=False),
    sa.Column('credit_hours', sa.Integer(), nullable=False),
    sa.Column('semester_number', sa.Integer(), nullable=False),
    sa.Column('prerequisite_course_ids', postgresql.ARRAY(sa.Integer()), server_default=sa.text("'{}'"), nullable=False),
    sa.CheckConstraint('NOT (id = ANY (prerequisite_course_ids))', name=op.f('ck_courses_not_own_prerequisite')),
    sa.CheckConstraint('credit_hours > 0', name=op.f('ck_courses_credit_hours_positive')),
    sa.CheckConstraint('semester_number > 0', name=op.f('ck_courses_semester_number_positive')),
    sa.ForeignKeyConstraint(['department_id'], ['departments.id'], name=op.f('fk_courses_department_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_courses')),
    sa.UniqueConstraint('course_code', name=op.f('uq_courses_course_code'))
    )
    op.create_index(op.f('ix_courses_department_id'), 'courses', ['department_id'], unique=False)
    op.create_table('students',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('registration_number', sa.String(length=30), nullable=False),
    sa.Column('department_id', sa.Integer(), nullable=False),
    sa.Column('admission_year', sa.Integer(), nullable=False),
    sa.Column('current_semester', sa.Integer(), nullable=False),
    sa.CheckConstraint('current_semester > 0', name=op.f('ck_students_current_semester_positive')),
    sa.ForeignKeyConstraint(['department_id'], ['departments.id'], name=op.f('fk_students_department_id')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_students_user_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_students')),
    sa.UniqueConstraint('registration_number', name=op.f('uq_students_registration_number')),
    sa.UniqueConstraint('user_id', name=op.f('uq_students_user_id'))
    )
    op.create_index(op.f('ix_students_department_id'), 'students', ['department_id'], unique=False)
    op.create_table('teachers',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('department_id', sa.Integer(), nullable=False),
    sa.Column('designation', sa.String(length=80), nullable=False),
    sa.ForeignKeyConstraint(['department_id'], ['departments.id'], name=op.f('fk_teachers_department_id')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_teachers_user_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_teachers')),
    sa.UniqueConstraint('user_id', name=op.f('uq_teachers_user_id'))
    )
    op.create_index(op.f('ix_teachers_department_id'), 'teachers', ['department_id'], unique=False)
    op.create_table('attendance',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('student_id', sa.Integer(), nullable=False),
    sa.Column('course_id', sa.Integer(), nullable=False),
    sa.Column('semester_id', sa.Integer(), nullable=False),
    sa.Column('attendance_date', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('marked_by', sa.Integer(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('present', 'absent', 'excused')", name=op.f('ck_attendance_status_allowed')),
    sa.ForeignKeyConstraint(['course_id'], ['courses.id'], name=op.f('fk_attendance_course_id')),
    sa.ForeignKeyConstraint(['marked_by'], ['users.id'], name=op.f('fk_attendance_marked_by')),
    sa.ForeignKeyConstraint(['semester_id'], ['semesters.id'], name=op.f('fk_attendance_semester_id')),
    sa.ForeignKeyConstraint(['student_id'], ['students.id'], name=op.f('fk_attendance_student_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_attendance')),
    sa.UniqueConstraint('student_id', 'course_id', 'attendance_date', name=op.f('uq_attendance_student_id_course_id_attendance_date'))
    )
    op.create_index(op.f('ix_attendance_course_id'), 'attendance', ['course_id'], unique=False)
    op.create_table('enrollments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('student_id', sa.Integer(), nullable=False),
    sa.Column('course_id', sa.Integer(), nullable=False),
    sa.Column('semester_id', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=20), server_default='registered', nullable=False),
    sa.Column('enrolled_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('registered', 'completed', 'withdrawn', 'incomplete')", name=op.f('ck_enrollments_status_allowed')),
    sa.ForeignKeyConstraint(['course_id'], ['courses.id'], name=op.f('fk_enrollments_course_id')),
    sa.ForeignKeyConstraint(['semester_id'], ['semesters.id'], name=op.f('fk_enrollments_semester_id')),
    sa.ForeignKeyConstraint(['student_id'], ['students.id'], name=op.f('fk_enrollments_student_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_enrollments')),
    sa.UniqueConstraint('student_id', 'course_id', 'semester_id', name=op.f('uq_enrollments_student_id_course_id_semester_id'))
    )
    op.create_index(op.f('ix_enrollments_course_id'), 'enrollments', ['course_id'], unique=False)
    op.create_table('fee_vouchers',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('student_id', sa.Integer(), nullable=False),
    sa.Column('semester_id', sa.Integer(), nullable=False),
    sa.Column('voucher_number', sa.String(length=40), nullable=False),
    sa.Column('total_amount', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('due_date', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=20), server_default='unpaid', nullable=False),
    sa.CheckConstraint("status IN ('unpaid', 'partially_paid', 'paid')", name=op.f('ck_fee_vouchers_status_allowed')),
    sa.CheckConstraint('total_amount > 0', name=op.f('ck_fee_vouchers_total_amount_positive')),
    sa.ForeignKeyConstraint(['semester_id'], ['semesters.id'], name=op.f('fk_fee_vouchers_semester_id')),
    sa.ForeignKeyConstraint(['student_id'], ['students.id'], name=op.f('fk_fee_vouchers_student_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_fee_vouchers')),
    sa.UniqueConstraint('voucher_number', name=op.f('uq_fee_vouchers_voucher_number'))
    )
    op.create_index(op.f('ix_fee_vouchers_student_id'), 'fee_vouchers', ['student_id'], unique=False)
    op.create_table('teacher_courses',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('teacher_id', sa.Integer(), nullable=False),
    sa.Column('course_id', sa.Integer(), nullable=False),
    sa.Column('semester_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['course_id'], ['courses.id'], name=op.f('fk_teacher_courses_course_id')),
    sa.ForeignKeyConstraint(['semester_id'], ['semesters.id'], name=op.f('fk_teacher_courses_semester_id')),
    sa.ForeignKeyConstraint(['teacher_id'], ['teachers.id'], name=op.f('fk_teacher_courses_teacher_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_teacher_courses')),
    sa.UniqueConstraint('teacher_id', 'course_id', 'semester_id', name=op.f('uq_teacher_courses_teacher_id_course_id_semester_id'))
    )
    op.create_index(op.f('ix_teacher_courses_course_id'), 'teacher_courses', ['course_id'], unique=False)
    op.create_table('payments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('voucher_id', sa.Integer(), nullable=False),
    sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('payment_date', sa.Date(), nullable=False),
    sa.Column('payment_method', sa.String(length=30), nullable=False),
    sa.Column('reference_number', sa.String(length=60), nullable=False),
    sa.CheckConstraint('amount > 0', name=op.f('ck_payments_amount_positive')),
    sa.ForeignKeyConstraint(['voucher_id'], ['fee_vouchers.id'], name=op.f('fk_payments_voucher_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_payments')),
    sa.UniqueConstraint('reference_number', name=op.f('uq_payments_reference_number'))
    )
    op.create_index(op.f('ix_payments_voucher_id'), 'payments', ['voucher_id'], unique=False)
    op.create_table('requests',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('student_id', sa.Integer(), nullable=False),
    sa.Column('request_type', sa.String(length=30), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('request_data', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'"), nullable=False),
    sa.Column('status', sa.String(length=10), server_default='pending', nullable=False),
    sa.Column('attendance_id', sa.Integer(), nullable=True),
    sa.Column('course_id', sa.Integer(), nullable=True),
    sa.Column('voucher_id', sa.Integer(), nullable=True),
    sa.Column('thread_id', sa.String(length=100), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(request_type <> 'attendance_correction' OR (attendance_id IS NOT NULL AND course_id IS NOT NULL)) AND (request_type <> 'fee_installment' OR voucher_id IS NOT NULL) AND (request_type <> 'prerequisite_exception' OR course_id IS NOT NULL)", name=op.f('ck_requests_has_linked_record')),
    sa.CheckConstraint("request_type IN ('attendance_correction', 'fee_installment', 'prerequisite_exception')", name=op.f('ck_requests_request_type_allowed')),
    sa.CheckConstraint("status IN ('pending', 'approved', 'rejected')", name=op.f('ck_requests_status_allowed')),
    sa.ForeignKeyConstraint(['attendance_id'], ['attendance.id'], name=op.f('fk_requests_attendance_id')),
    sa.ForeignKeyConstraint(['course_id'], ['courses.id'], name=op.f('fk_requests_course_id')),
    sa.ForeignKeyConstraint(['student_id'], ['students.id'], name=op.f('fk_requests_student_id')),
    sa.ForeignKeyConstraint(['voucher_id'], ['fee_vouchers.id'], name=op.f('fk_requests_voucher_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_requests')),
    sa.UniqueConstraint('thread_id', name=op.f('uq_requests_thread_id'))
    )
    op.create_index(op.f('ix_requests_status_request_type'), 'requests', ['status', 'request_type'], unique=False)
    op.create_index(op.f('ix_requests_student_id'), 'requests', ['student_id'], unique=False)
    op.create_table('results',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('enrollment_id', sa.Integer(), nullable=False),
    sa.Column('total_marks', sa.Numeric(precision=6, scale=2), nullable=True),
    sa.Column('obtained_marks', sa.Numeric(precision=6, scale=2), nullable=True),
    sa.Column('grade', sa.String(length=3), nullable=True),
    sa.Column('grade_points', sa.Numeric(precision=3, scale=2), nullable=True),
    sa.Column('result_status', sa.String(length=20), nullable=False),
    sa.CheckConstraint("result_status = 'incomplete' OR (total_marks IS NOT NULL AND obtained_marks IS NOT NULL AND grade IS NOT NULL AND grade_points IS NOT NULL)", name=op.f('ck_results_graded_has_marks')),
    sa.CheckConstraint("result_status IN ('pass', 'fail', 'incomplete')", name=op.f('ck_results_result_status_allowed')),
    sa.CheckConstraint('grade_points >= 0', name=op.f('ck_results_grade_points_not_negative')),
    sa.CheckConstraint('obtained_marks BETWEEN 0 AND total_marks', name=op.f('ck_results_obtained_marks_in_range')),
    sa.CheckConstraint('total_marks > 0', name=op.f('ck_results_total_marks_positive')),
    sa.ForeignKeyConstraint(['enrollment_id'], ['enrollments.id'], name=op.f('fk_results_enrollment_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_results')),
    sa.UniqueConstraint('enrollment_id', name=op.f('uq_results_enrollment_id'))
    )
    op.create_table('approvals',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('request_id', sa.Integer(), nullable=False),
    sa.Column('reviewer_id', sa.Integer(), nullable=False),
    sa.Column('decision', sa.String(length=10), nullable=False),
    sa.Column('comments', sa.Text(), nullable=True),
    sa.Column('reviewed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("decision IN ('approved', 'rejected')", name=op.f('ck_approvals_decision_allowed')),
    sa.ForeignKeyConstraint(['request_id'], ['requests.id'], name=op.f('fk_approvals_request_id')),
    sa.ForeignKeyConstraint(['reviewer_id'], ['users.id'], name=op.f('fk_approvals_reviewer_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_approvals')),
    sa.UniqueConstraint('request_id', name=op.f('uq_approvals_request_id'))
    )
    op.create_index(op.f('ix_approvals_reviewer_id'), 'approvals', ['reviewer_id'], unique=False)
    # Not autogenerated: the database refuses to change or delete audit rows.
    op.execute(
        """
        CREATE FUNCTION reject_audit_change() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'audit_logs is append-only';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_logs_append_only BEFORE UPDATE OR DELETE ON audit_logs
        FOR EACH ROW EXECUTE FUNCTION reject_audit_change()
        """
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_approvals_reviewer_id'), table_name='approvals')
    op.drop_table('approvals')
    op.drop_table('results')
    op.drop_index(op.f('ix_requests_student_id'), table_name='requests')
    op.drop_index(op.f('ix_requests_status_request_type'), table_name='requests')
    op.drop_table('requests')
    op.drop_index(op.f('ix_payments_voucher_id'), table_name='payments')
    op.drop_table('payments')
    op.drop_index(op.f('ix_teacher_courses_course_id'), table_name='teacher_courses')
    op.drop_table('teacher_courses')
    op.drop_index(op.f('ix_fee_vouchers_student_id'), table_name='fee_vouchers')
    op.drop_table('fee_vouchers')
    op.drop_index(op.f('ix_enrollments_course_id'), table_name='enrollments')
    op.drop_table('enrollments')
    op.drop_index(op.f('ix_attendance_course_id'), table_name='attendance')
    op.drop_table('attendance')
    op.drop_index(op.f('ix_teachers_department_id'), table_name='teachers')
    op.drop_table('teachers')
    op.drop_index(op.f('ix_students_department_id'), table_name='students')
    op.drop_table('students')
    op.drop_index(op.f('ix_courses_department_id'), table_name='courses')
    op.drop_table('courses')
    op.drop_table('departments')
    op.drop_index(op.f('ix_chat_sessions_user_id'), table_name='chat_sessions')
    op.drop_table('chat_sessions')
    op.drop_index(op.f('ix_audit_logs_entity_type_entity_id'), table_name='audit_logs')
    op.drop_index(op.f('ix_audit_logs_actor_id'), table_name='audit_logs')
    op.drop_table('audit_logs')
    op.drop_index('uq_users_email_lower', table_name='users')
    op.drop_index(op.f('ix_users_role_id'), table_name='users')
    op.drop_table('users')
    op.drop_table('semesters')
    op.drop_table('roles')
    op.execute("DROP FUNCTION reject_audit_change()")
