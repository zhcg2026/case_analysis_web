# -*- coding: utf-8 -*-
"""智慧平台一站通 v2.0 - 精简版后端"""
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import logging
import urllib.parse
import json
import requests
from sqlalchemy import create_engine, text
import datetime
from functools import wraps
import bcrypt

logger = logging.getLogger(__name__)

from dotenv import load_dotenv
if os.path.exists('.env.local'):
    load_dotenv('.env.local')
elif os.path.exists('../.env.local'):
    load_dotenv('../.env.local')
load_dotenv()

# 导入工具函数
try:
    from backend.helpers import (
        hash_password, verify_password, is_strong_password,
        check_login_attempts, record_failed_login, clear_login_attempts,
        generate_token, verify_token, protected, admin_required,
        get_json_payload
    )
except ImportError:
    from helpers import (
        hash_password, verify_password, is_strong_password,
        check_login_attempts, record_failed_login, clear_login_attempts,
        generate_token, verify_token, protected, admin_required,
        get_json_payload
    )

# 导入路由注册
try:
    from backend.auth_routes import register_auth_routes
except ImportError:
    from auth_routes import register_auth_routes



try:
    from backend.cms_routes import register_cms_routes
except ImportError:
    from cms_routes import register_cms_routes


# 旧通用知识库路由 knowledge_routes、立结案标准库路由 case_standards_routes 均已废弃
# （改由统一库 unified_kb 的 /api/kb/admin/* 承接），不再 import 与注册。

try:
    from backend.kb_routes import register_kb_routes
except ImportError:
    from kb_routes import register_kb_routes

try:
    from backend.map_routes import register_map_routes
except ImportError:
    from map_routes import register_map_routes

try:
    from backend.map_markers_routes import register_map_markers_routes
except ImportError:
    from map_markers_routes import register_map_markers_routes

try:
    from backend.analysis_routes import register_analysis_routes
except ImportError:
    from analysis_routes import register_analysis_routes

try:
    from backend.report_routes import register_report_routes
except ImportError:
    from report_routes import register_report_routes

try:
    from backend.template_export_routes import register_template_export_routes
except ImportError:
    from template_export_routes import register_template_export_routes

try:
    from backend.case_map_routes import register_case_map_routes
except ImportError:
    from case_map_routes import register_case_map_routes
# 数据管理路由
try:
    from backend.data_management_routes import register_data_management_routes
except ImportError:
    from data_management_routes import register_data_management_routes

# 归属判断路由
try:
    from backend.dispatch_routes import register_dispatch_routes
except ImportError:
    from dispatch_routes import register_dispatch_routes

# 数据备份路由
try:
    from backend.backup_routes import register_backup_routes
except ImportError:
    from backup_routes import register_backup_routes

# 数据清洗路由
try:
    from backend.data_cleaning_routes import register_data_cleaning_routes
except ImportError:
    from data_cleaning_routes import register_data_cleaning_routes

# 数据统计查询（只读汇总+反查）
try:
    from backend.data_stats_routes import register_data_stats_routes
except ImportError:
    from data_stats_routes import register_data_stats_routes

# 台账路由
try:
    from backend.ledger_routes import register_ledger_routes
except ImportError:
    from ledger_routes import register_ledger_routes

# 考核计分路由
try:
    from backend.assessment_routes import register_assessment_routes
except ImportError:
    from assessment_routes import register_assessment_routes

# 考核人工数据录入
try:
    from backend.assessment_manual_routes import register_assessment_manual_routes
except ImportError:
    from assessment_manual_routes import register_assessment_manual_routes

# 值班表路由
try:
    from backend.duty_routes import register_duty_routes
except ImportError:
    from duty_routes import register_duty_routes

# 值班记录路由
try:
    from backend.duty_record_routes import register_duty_record_routes
except ImportError:
    from duty_record_routes import register_duty_record_routes

# 特殊事项处置对照路由
try:
    from backend.special_matter_routes import register_special_matter_routes
except ImportError:
    from special_matter_routes import register_special_matter_routes

# 文件资料路由（台账管理-文件资料标签页）
try:
    from backend.notice_routes import register_notice_routes
except ImportError:
    from notice_routes import register_notice_routes

# 字典路由（大小类/立结案标准）
try:
    from backend.dict_routes import register_dict_routes
except ImportError:
    from dict_routes import register_dict_routes

# 创文问题处置路由（cyw_ 前缀新表，与现有案件表完全解耦）
try:
    from backend.cyw_routes import register_cyw_routes
except ImportError:
    from cyw_routes import register_cyw_routes

# 领导巡查问题台账路由（insp_ 前缀新表，与现有案件表完全解耦）
try:
    from backend.inspection_routes import register_inspection_routes
except ImportError:
    from inspection_routes import register_inspection_routes

# 月度分析报告路由
try:
    from backend.monthly_report.monthly_report_routes import register_monthly_report_routes
except ImportError:
    from monthly_report.monthly_report_routes import register_monthly_report_routes

# JWT配置
SECRET_KEY = os.getenv('JWT_SECRET_KEY')
if not SECRET_KEY:
    raise RuntimeError('JWT_SECRET_KEY 未配置，禁止启动')
TOKEN_EXPIRATION = int(os.getenv('TOKEN_EXPIRATION_SECONDS', str(24 * 60 * 60)))

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200MB 文件上传限制（文章视频可能较大）
CORS_ORIGINS = os.getenv('CORS_ORIGINS', '*')
if CORS_ORIGINS == '*':
    CORS(app, resources={r"/*": {"origins": "*", "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"], "allow_headers": ["Content-Type", "Authorization"], "expose_headers": ["Content-Disposition"]}})
else:
    origins_list = [origin.strip() for origin in CORS_ORIGINS.split(',')]
    CORS(app, resources={r"/*": {"origins": origins_list, "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"], "allow_headers": ["Content-Type", "Authorization"], "expose_headers": ["Content-Disposition"]}})

@app.route('/health')
def health_check():
    return jsonify({'status': 'ok'}), 200

# 数据库配置
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_NAME = os.getenv('DB_NAME', 'case_analysis')
DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT', '3306')

engine = None
Session = None
Base = None

try:
    from sqlalchemy.orm import declarative_base
    from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, Float, Date, UniqueConstraint
    from sqlalchemy.sql import func
    from sqlalchemy.orm import sessionmaker

    if not all([DB_USER, DB_PASSWORD, DB_HOST]):
        logger.warning("数据库配置不完整")
        raise Exception("数据库配置缺失")

    encoded_password = urllib.parse.quote_plus(DB_PASSWORD)
    engine = create_engine(f'mysql+pymysql://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4', pool_pre_ping=True, pool_recycle=3600)
    logger.info("数据库连接成功")

    Base = declarative_base()

    class User(Base):
        __tablename__ = 'users'
        id = Column(Integer, primary_key=True, autoincrement=True)
        username = Column(String(50), unique=True, nullable=False)
        password = Column(String(255), nullable=False)
        role = Column(String(20), nullable=False, default='user')
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class Permission(Base):
        __tablename__ = 'permissions'
        id = Column(Integer, primary_key=True, autoincrement=True)
        user_id = Column(Integer, nullable=False, unique=True)
        data_management = Column(Integer, nullable=False, default=0)
        data_analysis = Column(Integer, nullable=False, default=0)
        knowledge = Column(Integer, nullable=False, default=0)
        map = Column(Integer, nullable=False, default=0)
        case_map = Column(Integer, nullable=False, default=0)
        dispatch = Column(Integer, nullable=False, default=0)
        business = Column(Integer, nullable=False, default=0)
        data_cleaning = Column(Integer, nullable=False, default=0)
        dispatch_standards = Column(Integer, nullable=False, default=0)
        dispatch_query = Column(Integer, nullable=False, default=0)
        dispatch_special = Column(Integer, nullable=False, default=0)
        data_mgmt = Column(Integer, nullable=False, default=0)
        data_browse = Column(Integer, nullable=False, default=0)
        data_stats = Column(Integer, nullable=False, default=0)
        assessment_input = Column(Integer, nullable=False, default=0)
        assessment_input_platform = Column(Integer, nullable=False, default=0)
        assessment_input_collector = Column(Integer, nullable=False, default=0)
        assessment_exemption = Column(Integer, nullable=False, default=0)
        assessment_score = Column(Integer, nullable=False, default=0)
        ledger_maintenance = Column(Integer, nullable=False, default=0)
        ledger_meeting = Column(Integer, nullable=False, default=0)
        ledger_training = Column(Integer, nullable=False, default=0)
        ledger_docs = Column(Integer, nullable=False, default=0)
        ledger_monitor = Column(Integer, nullable=False, default=0)
        ledger_drone = Column(Integer, nullable=False, default=0)
        duty = Column(Integer, nullable=False, default=0)
        duty_schedule = Column(Integer, nullable=False, default=0)
        duty_records = Column(Integer, nullable=False, default=1)
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class Category(Base):
        __tablename__ = 'categories'
        id = Column(Integer, primary_key=True, autoincrement=True)
        name = Column(String(100), unique=True, nullable=False)
        slug = Column(String(100), unique=True, nullable=False)
        description = Column(String(500))
        order = Column(Integer, default=0)
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class Article(Base):
        __tablename__ = 'articles'
        id = Column(Integer, primary_key=True, autoincrement=True)
        title = Column(String(200), nullable=False)
        slug = Column(String(200), unique=True, nullable=False)
        content = Column(Text)
        summary = Column(String(500))
        category_id = Column(Integer, nullable=False)
        author_id = Column(Integer, nullable=False)
        status = Column(String(20), default='draft')
        view_count = Column(Integer, default=0)
        file_path = Column(String(500))
        video_path = Column(String(500))
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
        published_at = Column(DateTime(timezone=True))

    class BusinessPlatform(Base):
        __tablename__ = 'business_platforms'
        id = Column(Integer, primary_key=True, autoincrement=True)
        name = Column(String(100), nullable=False, unique=True)
        url = Column(String(500), nullable=False)
        image_path = Column(String(500))
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class SystemConfig(Base):
        __tablename__ = 'system_config'
        id = Column(Integer, primary_key=True, autoincrement=True)
        config_key = Column(String(100), unique=True, nullable=False)
        config_value = Column(Text)
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class OperationLog(Base):
        __tablename__ = 'operation_logs'
        id = Column(Integer, primary_key=True, autoincrement=True)
        user_id = Column(Integer, nullable=False)
        table_name = Column(String(100))
        operation_type = Column(String(20))
        record_id = Column(String(100))
        old_value = Column(Text)
        new_value = Column(Text)
        snapshot_data = Column(Text, comment='变更前快照JSON')
        created_at = Column(DateTime, default=datetime.datetime.now)

    class MapMarker(Base):
        """地图标记点表 - 存储中队岗亭等标记点数据"""
        __tablename__ = 'map_markers'
        id = Column(Integer, primary_key=True, autoincrement=True)
        category = Column(String(50), nullable=False, comment='分类：zhifa/huanwei/yuanlin/shizheng')
        subcategory = Column(String(50), nullable=False, comment='子类型：zhifa_post/huanwei_toilet等')
        name = Column(String(200), nullable=False, comment='名称')
        description = Column(Text, comment='描述')
        longitude = Column(Float, nullable=False, comment='经度')
        latitude = Column(Float, nullable=False, comment='纬度')
        images = Column(Text, comment='图片URL列表，JSON数组格式')
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class MaintenanceLedger(Base):
        """运维台账表"""
        __tablename__ = 'maintenance_ledger'
        id = Column(Integer, primary_key=True, autoincrement=True)
        title = Column(String(200), nullable=False, comment='故障标题')
        fault_level = Column(String(20), default='中', comment='故障等级：低/中/高/紧急')
        reporter = Column(String(50), nullable=False, comment='提报人')
        assignee = Column(String(50), comment='处理人')
        description = Column(Text, comment='问题描述')
        solution = Column(Text, comment='解决方案')
        status = Column(String(20), default='待处理', comment='状态：待处理/处理中/已解决')
        reported_at = Column(DateTime, comment='提报时间')
        resolved_at = Column(DateTime, comment='解决时间')
        notes = Column(Text, comment='备注')
        created_by = Column(Integer, comment='创建人ID')
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class MeetingLedger(Base):
        """会议台账表"""
        __tablename__ = 'meeting_ledger'
        id = Column(Integer, primary_key=True, autoincrement=True)
        meeting_time = Column(DateTime, nullable=False, comment='会议时间')
        title = Column(String(200), nullable=False, comment='会议主题')
        location = Column(String(200), comment='会议地点')
        attendees = Column(String(500), comment='参会人员')
        host = Column(String(50), comment='主持人')
        minutes = Column(Text, comment='会议纪要')
        images = Column(Text, comment='会议照片，JSON数组格式')
        created_by = Column(Integer, comment='创建人ID')
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class TrainingLedger(Base):
        """培训台账表"""
        __tablename__ = 'training_ledger'
        id = Column(Integer, primary_key=True, autoincrement=True)
        training_time = Column(DateTime, nullable=False, comment='培训时间')
        title = Column(String(200), nullable=False, comment='培训主题')
        location = Column(String(200), comment='培训地点')
        attendees = Column(String(500), comment='培训人员')
        trainer = Column(String(50), nullable=False, comment='培训人')
        content = Column(Text, comment='培训内容')
        images = Column(Text, comment='培训照片，JSON数组格式')
        created_by = Column(Integer, comment='创建人ID')
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class MonitorAccessLedger(Base):
        """外单位人员调取视频监控台账（线下流程登记）"""
        __tablename__ = 'monitor_access_ledger'
        id = Column(Integer, primary_key=True, autoincrement=True)
        unit_name = Column(String(200), nullable=False, comment='外单位名称')
        visitor_name = Column(String(50), nullable=False, comment='来访人姓名')
        id_type = Column(String(50), comment='证件类型，如警官证')
        id_no = Column(String(50), comment='证件号码')
        has_intro_letter = Column(Integer, default=0, comment='是否持介绍信:0/1')
        visit_time = Column(DateTime, comment='来访时间')
        purpose = Column(Text, comment='调取事由/关联事项')
        video_location = Column(String(200), comment='监控点位/位置')
        video_time_range = Column(String(200), comment='需调取的监控时段说明')
        has_application = Column(Integer, default=0, comment='是否已填调取申请表:0/1')
        leader_signed = Column(Integer, default=0, comment='领导是否签字:0/1')
        operator = Column(String(50), comment='平台经办人')
        status = Column(String(20), default='接待中', comment='接待中/申请中/已调取/已归档')
        notes = Column(Text, comment='备注')
        created_by = Column(Integer)
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class DroneFlightLedger(Base):
        """无人机飞行登记台账"""
        __tablename__ = 'drone_flight_ledger'
        id = Column(Integer, primary_key=True, autoincrement=True)
        flight_date = Column(Date, nullable=False, comment='飞行日期')
        location = Column(String(200), nullable=False, comment='飞行地点')
        purpose = Column(Text, nullable=False, comment='飞行目的')
        start_time = Column(DateTime, comment='飞行开始时间')
        end_time = Column(DateTime, comment='飞行结束时间')
        applicant = Column(String(50), comment='申请人')
        approver = Column(String(50), comment='批准领导')
        drone_model = Column(String(100), comment='无人机型号')
        keeper = Column(String(50), comment='保管人员')
        status = Column(String(20), default='待批准', comment='待批准/已批准/已完成/已取消')
        notes = Column(Text, comment='备注')
        created_by = Column(Integer)
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class DutyRecord(Base):
        """值班记录 - 一天两条(白班=统计+关注问题 / 夜班=事件流水),record_date+shift 唯一;
        夜班跨天事件按值班开始日期归档;统计为手动填报(案件库按月导入,日粒度对不上)"""
        __tablename__ = 'duty_records'
        __table_args__ = (UniqueConstraint('record_date', 'shift', name='uq_duty_record_date_shift'),)
        id = Column(Integer, primary_key=True, autoincrement=True)
        record_date = Column(Date, nullable=False, comment='值班日期')
        shift = Column(String(10), nullable=False, comment='班次:白班/夜班')
        members = Column(String(500), comment='值班人员,顿号分隔')
        is_normal = Column(Integer, default=0, comment='夜班一切正常标记:1=无事件')
        stat_reported = Column(Integer, comment='上报件数(白班)')
        stat_accepted = Column(Integer, comment='受理件数(白班)')
        stat_completed = Column(Integer, comment='办结件数(白班)')
        src_collector = Column(Integer, comment='采集员上报受理')
        src_patrol = Column(Integer, comment='重点领域日常巡查受理')
        src_12345 = Column(Integer, comment='12345系统转办')
        src_minhu = Column(Integer, comment='民呼我应')
        src_video = Column(Integer, comment='视频监控')
        src_ai = Column(Integer, comment='智能分析')
        src_public = Column(Integer, comment='市民举报系统受理')
        note = Column(Text, comment='备注(如系统故障说明)')
        created_by = Column(Integer, comment='创建人ID')
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class DutyRecordEvent(Base):
        """值班记录事件 - 白班"关注问题"(案件)与夜班"12345/市民来电"共用;
        时间线以JSON存事件内(仅展示/导出用,不做SQL聚合)"""
        __tablename__ = 'duty_record_events'
        id = Column(Integer, primary_key=True, autoincrement=True)
        record_id = Column(Integer, nullable=False, comment='关联duty_records.id')
        category = Column(String(20), nullable=False, comment='事件类别:12345/市民来电/关注问题')
        ticket_no = Column(String(50), comment='12345单号后缀或案件编号')
        caller_name = Column(String(50), comment='来电人姓名(夜班)')
        caller_phone = Column(String(30), comment='来电电话(夜班)')
        location = Column(String(200), comment='位置')
        description = Column(Text, comment='问题描述')
        timeline = Column(Text, comment='处置时间线JSON:[{time:"HH:MM",text}]')
        result = Column(Text, comment='处理结果/派遣去向')
        sort_order = Column(Integer, default=0)
        created_at = Column(DateTime(timezone=True), server_default=func.now())

    class SpecialMatter(Base):
        """特殊事项处置对照表 - 大小类标准之外的特例(移交历史等原因),
        供案件归属判断时速查"谁实际管";纯展示清单,admin维护"""
        __tablename__ = 'special_matters'
        id = Column(Integer, primary_key=True, autoincrement=True)
        matter = Column(String(200), nullable=False, comment='事项/路段,如:圣惠南路')
        dept = Column(String(100), nullable=False, comment='处置部门,如:市政工程部')
        contact = Column(String(50), comment='联系人')
        phone = Column(String(30), comment='联系电话')
        note = Column(String(500), comment='备注(如:未移交,暂由…负责)')
        created_by = Column(Integer, comment='创建人ID')
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class NoticeDoc(Base):
        """文件资料 - 其他单位发给平台的文件/通知归集(如:某某事项不考核、
        某路段开挖施工暂不采集);台账管理页展示,登录用户均可维护(与台账模块一致)"""
        __tablename__ = 'notice_docs'
        id = Column(Integer, primary_key=True, autoincrement=True)
        title = Column(String(200), nullable=False, comment='标题')
        tag = Column(String(50), comment='类型标签:考核豁免/采集豁免/通知公告等,自由填写')
        source = Column(String(100), comment='发文单位')
        doc_date = Column(Date, comment='文件日期')
        content = Column(Text, comment='内容说明')
        attachments = Column(Text, comment='附件JSON:[{name,path}]')
        pinned = Column(Integer, default=0, comment='置顶标记')
        created_by = Column(Integer, comment='创建人ID')
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class PlatformEvent(Base):
        """平台大事记：保留原始时间表达，sort_key 仅用于时间轴排序。"""
        __tablename__ = 'platform_events'
        id = Column(Integer, primary_key=True, autoincrement=True)
        event_time = Column(String(100), nullable=False, comment='原始时间表达，如2020年底')
        content = Column(Text, nullable=False, comment='事件内容')
        sort_key = Column(Integer, nullable=False, default=0, comment='排序键 YYYYMMDD')
        visible = Column(Integer, nullable=False, default=1, comment='是否展示：1是0否')
        created_by = Column(Integer, comment='创建人ID')
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    class DutySchedule(Base):
        """值班表 - 按(日期,班次)结构化存储，班次名自由扩展；
        is_holiday/note 为节假日排班预留（详见 duty_routes.py 模块注释）"""
        __tablename__ = 'duty_schedule'
        id = Column(Integer, primary_key=True, autoincrement=True)
        duty_date = Column(Date, nullable=False, comment='值班日期')
        shift = Column(String(50), nullable=False, comment='班次名：白班/夜班/中班等，自由扩展')
        members = Column(String(500), nullable=False, comment='值班人员，顿号分隔')
        is_holiday = Column(Integer, default=0, comment='节假日排班标记（预留）')
        note = Column(String(200), comment='备注（如节假日名称）')
        created_by = Column(Integer, comment='创建人ID')
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # 创建数据库表
    import time as _time
    for _retry in range(5):
        try:
            Base.metadata.create_all(engine)
            break
        except Exception as e:
            err_str = str(e).lower()
            if "already exists" in err_str or "concurrent" in err_str or "being modified" in err_str:
                if _retry < 4:
                    _time.sleep(1 + _retry)
                    continue
                logger.warning(f"数据库表创建跳过: {e}")
            else:
                raise

    Session = sessionmaker(bind=engine)

    # 自动迁移：确保 permissions 表包含菜单级权限列
    try:
        _perm_migrations = [
            ("knowledge", "TINYINT(1) DEFAULT 0"),
            ("case_map", "TINYINT(1) DEFAULT 0"),
            ("dispatch", "TINYINT(1) DEFAULT 0"),
            ("data_cleaning", "TINYINT(1) DEFAULT 0"),
            ("ledger", "TINYINT(1) DEFAULT 0"),
            ("assessment", "TINYINT(1) DEFAULT 0"),
            # 菜单树细化列
            ("dispatch_standards", "TINYINT(1) DEFAULT 0"),
            ("dispatch_query", "TINYINT(1) DEFAULT 0"),
            ("dispatch_special", "TINYINT(1) DEFAULT 0"),
            ("data_mgmt", "TINYINT(1) DEFAULT 0"),
            ("data_browse", "TINYINT(1) DEFAULT 0"),
            ("data_stats", "TINYINT(1) DEFAULT 0"),
            ("assessment_input", "TINYINT(1) DEFAULT 0"),
            ("assessment_input_platform", "TINYINT(1) DEFAULT 0"),
            ("assessment_input_collector", "TINYINT(1) DEFAULT 0"),
            ("assessment_exemption", "TINYINT(1) DEFAULT 0"),
            ("assessment_score", "TINYINT(1) DEFAULT 0"),
            ("ledger_maintenance", "TINYINT(1) DEFAULT 0"),
            ("ledger_meeting", "TINYINT(1) DEFAULT 0"),
            ("ledger_training", "TINYINT(1) DEFAULT 0"),
            ("ledger_docs", "TINYINT(1) DEFAULT 0"),
            ("ledger_monitor", "TINYINT(1) DEFAULT 0"),
            ("ledger_drone", "TINYINT(1) DEFAULT 0"),
            ("duty", "TINYINT(1) DEFAULT 0"),
            ("duty_schedule", "TINYINT(1) DEFAULT 0"),
            ("duty_records", "TINYINT(1) DEFAULT 1"),
            ("cyw", "TINYINT(1) DEFAULT 0"),
            ("cyw_input", "TINYINT(1) DEFAULT 0"),
            ("cyw_ledger", "TINYINT(1) DEFAULT 0"),
            ("cyw_report", "TINYINT(1) DEFAULT 0"),
            ("cyw_analysis", "TINYINT(1) DEFAULT 0"),
            ("cyw_dict", "TINYINT(1) DEFAULT 0"),
            ("cyw_check", "TINYINT(1) DEFAULT 0"),
            ("cyw_requirement", "TINYINT(1) DEFAULT 0"),
            ("inspection", "TINYINT(1) DEFAULT 0"),
            # 遗留/历史权限列：NOT NULL 且无默认值会导致创建用户 INSERT 失败
            ("cases", "TINYINT(1) DEFAULT 0"),
            ("huiwentai", "TINYINT(1) DEFAULT 0"),
            ("spotcheck", "TINYINT(1) DEFAULT 0"),
            ("dashboard", "TINYINT(1) DEFAULT 0"),
            ("data_management", "TINYINT(1) DEFAULT 0"),
            ("flood_monitor", "TINYINT(1) DEFAULT 0"),
        ]
        with engine.connect() as _conn:
            _cols = {r[0] for r in _conn.execute(text("SHOW COLUMNS FROM permissions"))}
            for _col_name, _col_def in _perm_migrations:
                if _col_name not in _cols:
                    _conn.execute(text(f"ALTER TABLE permissions ADD COLUMN {_col_name} {_col_def}"))
                    _conn.commit()
                    logger.info(f"permissions 表新增列: {_col_name}")
            # 已存在但 NOT NULL 且无默认值的列（如遗留 cases/huiwentai）补 DEFAULT，避免创建用户 1364
            _col_rows = list(_conn.execute(text("SHOW COLUMNS FROM permissions")))
            for r in _col_rows:
                _cname, _ctype, _cnull, _cdef = r[0], r[1], r[2], r[4]
                if _cname in ('id', 'user_id', 'created_at', 'updated_at'):
                    continue
                if str(_cnull).upper() == 'NO' and _cdef is None:
                    # 保留 NOT NULL，同时补默认值，避免创建用户 INSERT 1364
                    _conn.execute(text(f"ALTER TABLE permissions MODIFY {_cname} {_ctype} NOT NULL DEFAULT 0"))
                    _conn.commit()
                    logger.info(f"permissions 表补齐默认值: {_cname}")
        # 一次性兼容：用父级权限回填子级（仅当子级全 0 时更合理，简化为直接覆盖新列首次迁移后的默认值）
        with engine.connect() as _conn:
            _cols2 = {r[0] for r in _conn.execute(text("SHOW COLUMNS FROM permissions"))}
            if 'dispatch_standards' in _cols2 and 'dispatch' in _cols2:
                _conn.execute(text("""
                    UPDATE permissions SET
                      dispatch_standards = dispatch,
                      dispatch_query = dispatch,
                      dispatch_special = dispatch,
                      data_mgmt = data_cleaning,
                      data_browse = COALESCE(data_management, 0),
                      assessment_score = assessment,
                      ledger_maintenance = ledger,
                      ledger_meeting = ledger,
                      ledger_training = ledger,
                      ledger_docs = ledger,
                      duty = duty_records
                    WHERE dispatch_standards = 0 AND dispatch_query = 0 AND dispatch_special = 0
                      AND assessment_score = 0 AND ledger_maintenance = 0
                      AND data_mgmt = 0
                """))
                _conn.commit()
            if 'assessment_input_platform' in _cols2 and 'assessment_input' in _cols2:
                _conn.execute(text("""
                    UPDATE permissions SET
                      assessment_input_platform = assessment_input,
                      assessment_input_collector = assessment_input
                    WHERE assessment_input_platform = 0 AND assessment_input_collector = 0
                      AND assessment_input = 1
                """))
                _conn.commit()
            if 'assessment_input_platform' in _cols2:
                _conn.execute(text("""
                    UPDATE permissions SET
                      assessment_input_platform = assessment_score,
                      assessment_input_collector = assessment_score
                    WHERE assessment_input_platform = 0 AND assessment_input_collector = 0
                      AND assessment_score = 1
                """))
                _conn.commit()
    except Exception as _e:
        logger.warning(f"permissions 表迁移检查失败: {_e}")

    # 自动迁移：确保 articles 表包含 video_path 列（文章视频）
    try:
        with engine.connect() as _conn:
            _cols = {r[0] for r in _conn.execute(text("SHOW COLUMNS FROM articles"))}
            if 'video_path' not in _cols:
                _conn.execute(text("ALTER TABLE articles ADD COLUMN video_path VARCHAR(500) COMMENT '文章视频URL'"))
                _conn.commit()
                logger.info("articles 表新增列: video_path")
    except Exception as _e:
        logger.warning(f"articles 表迁移检查失败: {_e}")

    # 自动迁移：确保 operation_logs 表包含 snapshot_data 列（变更前快照，用于回滚）
    # 并对批量操作所需的容量扩容：record_id 存逗号分隔的ID列表（批量可达数千字符），
    # snapshot_data 存整批记录快照（百余条即可超过 TEXT 的 64KB 上限），否则报 1406 Data too long。
    try:
        with engine.connect() as _conn:
            _cols = {r[0]: (r[1] or '') for r in _conn.execute(text("SHOW COLUMNS FROM operation_logs"))}
            _changed = False
            if 'snapshot_data' not in _cols:
                _conn.execute(text("ALTER TABLE operation_logs ADD COLUMN snapshot_data TEXT COMMENT '变更前快照JSON'"))
                _cols['snapshot_data'] = 'text'
                _changed = True
                logger.info("operation_logs 表新增列: snapshot_data")
            if _cols.get('record_id', '').lower().startswith('varchar'):
                _conn.execute(text("ALTER TABLE operation_logs MODIFY record_id TEXT COMMENT '受影响记录ID列表(逗号分隔)'"))
                _cols['record_id'] = 'text'
                _changed = True
                logger.info("operation_logs.record_id 扩容为 TEXT")
            if _cols.get('snapshot_data', '').lower() == 'text':
                _conn.execute(text("ALTER TABLE operation_logs MODIFY snapshot_data MEDIUMTEXT COMMENT '变更前快照JSON'"))
                _cols['snapshot_data'] = 'mediumtext'
                _changed = True
                logger.info("operation_logs.snapshot_data 扩容为 MEDIUMTEXT")
            if _changed:
                _conn.commit()
    except Exception as _e:
        logger.warning(f"operation_logs 表迁移检查失败: {_e}")

    # 注册认证路由
    register_auth_routes(app=app, Session=Session, User=User, engine=engine)
    logger.info("认证路由注册成功")



    # 注册CMS路由
    register_cms_routes(app=app, Session=Session, Category=Category, Article=Article,
                        PlatformEvent=PlatformEvent, admin_required=admin_required)
    logger.info("CMS路由注册成功")


    # 旧通用知识库路由（knowledge_routes / rag.knowledge_base）与立结案标准库路由
    #（case_standards_routes / case_standards.*）均已废弃：
    # 前端"系统管理-知识库管理"现已对接统一库 unified_kb 的 /api/kb/admin/* 接口，
    # 立结案标准内容并入 unified_kb 的 doc_type=standard，由统一库管理接口接管。
    # 故不再注册 knowledge_routes 与 case_standards_routes。

    # 注册地图路由
    try:
        register_map_routes(app=app)
        logger.info("地图路由注册成功")
    except Exception as e:
        logger.warning(f"地图路由注册失败: {e}")

    # 注册地图标记点路由
    try:
        register_map_markers_routes(app=app, protected=protected, admin_required=admin_required, Session=Session)
        logger.info("地图标记点路由注册成功")
    except Exception as e:
        logger.warning(f"地图标记点路由注册失败: {e}")

    # 注册数据分析路由
    try:
        register_analysis_routes(app=app, engine=engine)
        logger.info("数据分析路由注册成功")
    except Exception as e:
        logger.warning(f"数据分析路由注册失败: {e}")

    # 注册报告模板路由
    try:
        register_report_routes(app=app, engine=engine)
    except Exception as e:
        logger.warning(f"报告模板路由注册失败: {e}")

    # 注册模板导出路由
    try:
        register_template_export_routes(app=app, engine=engine)
        logger.info("模板导出路由注册成功")
    except Exception as e:
        logger.warning(f"模板导出路由注册失败: {e}")

    try:
        register_case_map_routes(app=app, engine=engine, protected=protected)
        logger.info("案件地图路由注册成功")
    except Exception as e:
        logger.warning(f"案件地图路由注册失败: {e}")

    # 数据管理路由
    try:
        register_data_management_routes(app=app, engine=engine, protected=protected, admin_required=admin_required)
        logger.info("数据管理路由注册成功")
    except Exception as e:
        logger.warning(f"数据管理路由注册失败: {e}")

    # 数据统计查询
    try:
        register_data_stats_routes(app=app, engine=engine, protected=protected)
        logger.info("数据统计查询路由注册成功")
    except Exception as e:
        logger.warning(f"数据统计查询路由注册失败: {e}")

    # 归属判断路由
    try:
        register_dispatch_routes(app=app, protected=protected, engine=engine)
        logger.info("归属判断路由注册成功")
    except Exception as e:
        logger.warning(f"归属判断路由注册失败: {e}")

    # 数据备份路由
    try:
        register_backup_routes(app=app, engine=engine, protected=protected, admin_required=admin_required)
        logger.info("数据备份路由注册成功")
    except Exception as e:
        logger.warning(f"数据备份路由注册失败: {e}")

    # 数据清洗路由
    try:
        register_data_cleaning_routes(app=app, engine=engine)
        logger.info("数据清洗路由注册成功")
    except Exception as e:
        logger.warning(f"数据清洗路由注册失败: {e}")

    # 台账路由
    try:
        register_ledger_routes(app=app, Session=Session, MaintenanceLedger=MaintenanceLedger, MeetingLedger=MeetingLedger, TrainingLedger=TrainingLedger, protected=protected)
        logger.info("台账路由注册成功")
    except Exception as e:
        logger.warning(f"台账路由注册失败: {e}")

    # 台账扩展：调监控 / 无人机
    try:
        from backend.ledger_extra_routes import register_ledger_extra_routes
    except ImportError:
        from ledger_extra_routes import register_ledger_extra_routes
    try:
        register_ledger_extra_routes(
            app=app, Session=Session,
            MonitorAccessLedger=MonitorAccessLedger,
            DroneFlightLedger=DroneFlightLedger,
            SystemConfig=SystemConfig,
            protected=protected,
        )
        logger.info("调监控/无人机台账路由注册成功")
    except Exception as e:
        logger.warning(f"调监控/无人机台账路由注册失败: {e}")

    # 考核计分路由
    try:
        register_assessment_routes(app=app, engine=engine, protected=protected, admin_required=admin_required)
        logger.info("考核计分路由注册成功")
    except Exception as e:
        logger.warning(f"考核计分路由注册失败: {e}")

    # 考核人工数据录入
    try:
        register_assessment_manual_routes(app=app, engine=engine, protected=protected, admin_required=admin_required)
        logger.info("考核人工数据路由注册成功")
    except Exception as e:
        logger.warning(f"考核人工数据路由注册失败: {e}")

    # 字典路由
    try:
        register_dict_routes(app=app, engine=engine, protected=protected, admin_required=admin_required)
        logger.info("字典路由注册成功")
    except Exception as e:
        logger.warning(f"字典路由注册失败: {e}")

    # 月度分析报告路由
    try:
        register_monthly_report_routes(app=app, engine=engine, protected=protected)
        logger.info("月度分析报告路由注册成功")
    except Exception as e:
        logger.warning(f"月度分析报告路由注册失败: {e}")

    # 考核月报（运行月报）路由
    try:
        try:
            from backend.assessment_report.assessment_report_routes import register_assessment_report_routes
        except ImportError:
            from assessment_report.assessment_report_routes import register_assessment_report_routes
        register_assessment_report_routes(app=app, engine=engine, protected=protected)
        logger.info("考核月报路由注册成功")
    except Exception as e:
        logger.warning(f"考核月报路由注册失败: {e}")

    # 值班表路由（首页今日值班 + 管理页值班表管理）
    try:
        register_duty_routes(app=app, Session=Session, DutySchedule=DutySchedule, protected=protected, admin_required=admin_required)
        logger.info("值班表路由注册成功")
    except Exception as e:
        logger.warning(f"值班表路由注册失败: {e}")

    # 值班记录路由（白班统计/夜班事件流水，前端值班记录页）
    try:
        register_duty_record_routes(app=app, Session=Session, DutyRecord=DutyRecord, DutyRecordEvent=DutyRecordEvent, protected=protected, admin_required=admin_required)
        logger.info("值班记录路由注册成功")
    except Exception as e:
        logger.warning(f"值班记录路由注册失败: {e}")

    # 特殊事项处置对照路由（案件归属页左面板展示，admin维护）
    try:
        register_special_matter_routes(app=app, Session=Session, SpecialMatter=SpecialMatter, protected=protected, admin_required=admin_required)
        logger.info("特殊事项路由注册成功")
    except Exception as e:
        logger.warning(f"特殊事项路由注册失败: {e}")

    # 文件资料路由（台账管理-文件资料标签页）
    try:
        register_notice_routes(app=app, Session=Session, NoticeDoc=NoticeDoc, protected=protected)
        logger.info("文件资料路由注册成功")
    except Exception as e:
        logger.warning(f"文件资料路由注册失败: {e}")

    # 创文问题处置路由（快速录入/台账/详单/日报，字典admin维护、案件凭cyw_input/cyw_ledger权限）
    try:
        register_cyw_routes(app=app, Session=Session, engine=engine, protected=protected, admin_required=admin_required)
        logger.info("创文问题处置路由注册成功")
    except Exception as e:
        logger.warning(f"创文问题处置路由注册失败: {e}")

    # 领导巡查问题台账路由（导入/查询/统计/疑似重复人工确认/导出，凭 inspection 权限）
    try:
        register_inspection_routes(app=app, Session=Session, engine=engine, protected=protected, admin_required=admin_required)
        logger.info("巡查问题台账路由注册成功")
    except Exception as e:
        logger.warning(f"巡查问题台账路由注册失败: {e}")

except Exception as e:
    logger.error(f"数据库初始化失败: {e}")
    engine = None
    Session = None

# 知识库查询日志表（kb_query_log）：纯新增表，CREATE TABLE IF NOT EXISTS，
# 不动任何既有业务表；建表失败只 warning，不影响主流程
def ensure_kb_log_table(eng):
    if eng is None:
        return
    try:
        with eng.begin() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS kb_query_log (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    question VARCHAR(500) NOT NULL COMMENT '用户问题',
                    username VARCHAR(50) NULL COMMENT '提问用户',
                    hit_count INT NOT NULL DEFAULT 0 COMMENT '召回条数',
                    top_titles VARCHAR(1000) NULL COMMENT 'top3标题JSON',
                    doc_types VARCHAR(200) NULL COMMENT '命中文档类型JSON',
                    llm_ok TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'LLM是否响应',
                    json_ok TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'LLM是否按JSON输出',
                    degraded TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否走了降级直出',
                    no_answer_fixed TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'LLM误报无内容是否被兜底纠正',
                    dispatch_status VARCHAR(40) NULL COMMENT '派单判定状态',
                    llm_ms INT NOT NULL DEFAULT 0 COMMENT 'LLM耗时ms',
                    total_ms INT NOT NULL DEFAULT 0 COMMENT '全链路耗时ms',
                    feedback TINYINT(1) NULL COMMENT '用户反馈1有用0没用',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    KEY idx_created (created_at),
                    KEY idx_question (question(100))
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='知识库问答查询日志'
            """))
    except Exception as e:
        logger.warning(f"kb_query_log 建表失败（不影响主流程）: {e}")

ensure_kb_log_table(engine)

# 注册统一知识库路由（不依赖 MySQL 检索本身独立可用；注入 Session 仅用于查询日志）
try:
    register_kb_routes(app=app, protected=protected, admin_required=admin_required, Session=Session)
    logger.info("统一知识库路由注册成功")
except Exception as e:
    logger.warning(f"统一知识库路由注册失败: {e}")

# 知识库检索预热：gunicorn 每 worker 各自 import 本模块，起后台线程提前构建 BM25
# 索引并打通 Milvus/Ollama 链路，把用户首问约 7s 的冷启动（6451 条全量分词）摊到
# 容器启动阶段。KB_WARMUP=0 可关闭。预热是 best-effort，失败不影响正常使用。
def _kb_warmup():
    import time as _t
    _t.sleep(5)  # 等 worker 完成绑定就绪
    try:
        from kb_store import search as _kb_search
        _kb_search("知识库预热")
        logger.info("知识库检索预热完成（BM25 索引已构建）")
    except Exception as e:
        logger.warning(f"知识库检索预热失败（不影响使用，首问会稍慢）: {e}")
    # LLM 预热：实测进程内首次调用豆包要 ~50s（Ark 连接冷启动），正好顶穿单次
    # 50s 预算把首问拖成降级回答；启动时先打一次极小调用把连接池焐热。
    # KB_WARMUP_LLM=0 可关闭；同样 best-effort。
    if os.getenv('KB_WARMUP_LLM', '1') == '1':
        try:
            from kb_common import call_llm as _kb_call_llm
            _t0 = _t.time()
            _kb_call_llm("只回复两个字：正常", provider=None, timeout=60)
            logger.info(f"知识库 LLM 预热完成（{_t.time() - _t0:.1f}s）")
        except Exception as e:
            logger.warning(f"知识库 LLM 预热失败（不影响使用，首问可能稍慢）: {e}")

if os.getenv('KB_WARMUP', '1') == '1':
    try:
        import threading
        threading.Thread(target=_kb_warmup, daemon=True, name="kb-warmup").start()
    except Exception:
        pass

# 文件上传路由
@app.route('/uploads/<path:filename>')
def serve_upload(filename):
    upload_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
    return send_from_directory(upload_dir, filename)


# 报告静态目录（月度分析报告 HTML / echarts 本地副本 / 报告 docx 缓存）
@app.route('/reports/<path:filename>')
def serve_reports(filename):
    reports_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reports')
    return send_from_directory(reports_dir, filename)


# ===================== 图片上传（系统 Logo / 文章配图等） =====================
# 接收 multipart 文件（字段名 file），保存至 backend/uploads/，返回可访问 URL。
# 返回字段兼容前端：location（wangEditor 文章配图用）与 url（系统设置回填用）。
ALLOWED_IMAGE_EXT = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}

@app.route('/api/upload/image', methods=['POST'])
@admin_required
def upload_image():
    try:
        if 'file' not in request.files:
            return jsonify({'error': '请选择图片文件'}), 400
        file = request.files['file']
        if not file or not file.filename:
            return jsonify({'error': '请选择图片文件'}), 400
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in ALLOWED_IMAGE_EXT:
            return jsonify({'error': '仅支持 jpg/png/gif/webp/bmp 图片格式'}), 400
        upload_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        import uuid
        save_name = f"{uuid.uuid4().hex}{ext}"
        save_path = os.path.join(upload_dir, save_name)
        file.save(save_path)
        url = f"/uploads/{save_name}"
        return jsonify({'success': True, 'location': url, 'url': url})
    except Exception as e:
        logger.warning(f"上传图片失败: {e}")
        return jsonify({'error': '上传失败'}), 500


# ===================== 附件上传（文章附件等） =====================
# 接收 multipart 文件（字段名 file），保存至 backend/uploads/，返回 file_path。
# 前端 Admin.vue handleFileUpload 期望 response.data.file_path。
ALLOWED_FILE_EXT = {'.doc', '.docx', '.xls', '.xlsx', '.pdf', '.ppt', '.pptx',
                    '.txt', '.csv', '.zip', '.rar', '.md', '.html',
                    '.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}

@app.route('/api/upload/file', methods=['POST'])
@admin_required
def upload_file():
    try:
        if 'file' not in request.files:
            return jsonify({'error': '请选择文件'}), 400
        file = request.files['file']
        if not file or not file.filename:
            return jsonify({'error': '请选择文件'}), 400
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in ALLOWED_FILE_EXT:
            return jsonify({'error': '不支持的文件类型，仅允许文档/表格/压缩包/图片'}), 400
        upload_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        import uuid
        save_name = f"{uuid.uuid4().hex}{ext}"
        save_path = os.path.join(upload_dir, save_name)
        file.save(save_path)
        url = f"/uploads/{save_name}"
        return jsonify({'success': True, 'file_path': url, 'url': url})
    except Exception as e:
        logger.warning(f"上传文件失败: {e}")
        return jsonify({'error': '上传失败'}), 500


# ===================== 视频上传（文章视频） =====================
# 接收 multipart 文件（字段名 file），保存至 backend/uploads/，返回 file_path。
# 仅允许浏览器可直接播放的格式；/uploads/ 静态路由基于 send_from_directory，
# 自动支持 Range 请求，前端 <video> 可拖动进度条。
ALLOWED_VIDEO_EXT = {'.mp4', '.webm', '.ogg', '.ogv', '.mov', '.m4v'}

@app.route('/api/upload/video', methods=['POST'])
@admin_required
def upload_video():
    try:
        if 'file' not in request.files:
            return jsonify({'error': '请选择视频文件'}), 400
        file = request.files['file']
        if not file or not file.filename:
            return jsonify({'error': '请选择视频文件'}), 400
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in ALLOWED_VIDEO_EXT:
            return jsonify({'error': '仅支持 mp4/webm/ogg/mov/m4v 视频格式，推荐 mp4'}), 400
        upload_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        import uuid
        save_name = f"{uuid.uuid4().hex}{ext}"
        save_path = os.path.join(upload_dir, save_name)
        file.save(save_path)
        url = f"/uploads/{save_name}"
        return jsonify({'success': True, 'file_path': url, 'url': url})
    except Exception as e:
        logger.warning(f"上传视频失败: {e}")
        return jsonify({'error': '上传失败'}), 500


# ===================== 业务平台管理 =====================
@app.route('/api/business-platforms', methods=['GET'])
@protected
def get_business_platforms():
    try:
        if Session is None:
            return jsonify({'platforms': []})
        with Session() as session:
            platforms = session.query(BusinessPlatform).order_by(BusinessPlatform.created_at.desc()).all()
            result = []
            for p in platforms:
                result.append({
                    'id': p.id,
                    'name': p.name,
                    'url': p.url,
                    'image_path': p.image_path,
                    'created_at': p.created_at.strftime('%Y-%m-%d %H:%M:%S') if p.created_at else None,
                    'updated_at': p.updated_at.strftime('%Y-%m-%d %H:%M:%S') if p.updated_at else None
                })
            return jsonify({'platforms': result})
    except Exception as e:
        logger.warning(f"获取业务平台失败: {e}")
        return jsonify({'error': '获取失败'}), 500


@app.route('/api/business-platforms', methods=['POST'])
@protected
def create_business_platform():
    try:
        data = request.get_json()
        name = data.get('name', '').strip()
        url = data.get('url', '').strip()
        image_path = data.get('image_path', '')

        if not name:
            return jsonify({'error': '平台名称不能为空'}), 400
        if not url:
            return jsonify({'error': '链接地址不能为空'}), 400

        if Session is None:
            return jsonify({'error': '数据库未连接'}), 503

        with Session() as session:
            existing = session.query(BusinessPlatform).filter_by(name=name).first()
            if existing:
                return jsonify({'error': '平台名称已存在'}), 400

            platform = BusinessPlatform(name=name, url=url, image_path=image_path)
            session.add(platform)
            session.commit()

            return jsonify({'id': platform.id, 'name': platform.name, 'message': '创建成功'}), 201
    except Exception as e:
        logger.warning(f"创建业务平台失败: {e}")
        return jsonify({'error': '创建失败'}), 500


@app.route('/api/business-platforms/<int:id>', methods=['PUT'])
@protected
def update_business_platform(id):
    try:
        if Session is None:
            return jsonify({'error': '数据库未连接'}), 503

        with Session() as session:
            platform = session.query(BusinessPlatform).filter_by(id=id).first()
            if not platform:
                return jsonify({'error': '平台不存在'}), 404

            data = request.get_json()
            if 'name' in data:
                platform.name = data['name'].strip()
            if 'url' in data:
                platform.url = data['url'].strip()
            if 'image_path' in data:
                platform.image_path = data['image_path']

            session.commit()
            return jsonify({'message': '更新成功'})
    except Exception as e:
        logger.warning(f"更新业务平台失败: {e}")
        return jsonify({'error': '更新失败'}), 500


@app.route('/api/business-platforms/<int:id>', methods=['DELETE'])
@protected
def delete_business_platform(id):
    try:
        if Session is None:
            return jsonify({'error': '数据库未连接'}), 503

        with Session() as session:
            platform = session.query(BusinessPlatform).filter_by(id=id).first()
            if not platform:
                return jsonify({'error': '平台不存在'}), 404

            session.delete(platform)
            session.commit()
            return jsonify({'message': '删除成功'})
    except Exception as e:
        logger.warning(f"删除业务平台失败: {e}")
        return jsonify({'error': '删除失败'}), 500


# ===================== 系统配置（系统名称 / Logo） =====================
# GET 公开：仅用于前端展示品牌，不含敏感信息；POST 需管理员
@app.route('/api/system/config', methods=['GET'])
def get_system_config():
    default = {'system_name': '智慧平台一站通', 'system_logo': ''}
    try:
        if Session is None:
            return jsonify(default)
        with Session() as session:
            rows = session.query(SystemConfig).all()
            cfg = {r.config_key: r.config_value for r in rows}
            result = {
                'system_name': (cfg.get('system_name') or default['system_name']),
                'system_logo': (cfg.get('system_logo') or default['system_logo']),
            }
            # 首次访问补种默认值，保证设置页有可读写数据
            need_seed = []
            if 'system_name' not in cfg:
                need_seed.append(('system_name', default['system_name']))
            if 'system_logo' not in cfg:
                need_seed.append(('system_logo', default['system_logo']))
            if need_seed:
                for k, v in need_seed:
                    session.add(SystemConfig(config_key=k, config_value=v))
                session.commit()
            return jsonify(result)
    except Exception as e:
        logger.warning(f"获取系统配置失败: {e}")
        return jsonify(default)


@app.route('/api/system/config', methods=['POST'])
@admin_required
def update_system_config():
    try:
        data = request.get_json(force=True, silent=True) or {}
        name = (data.get('system_name') or '').strip()
        logo = (data.get('system_logo') or '').strip()
        if not name:
            return jsonify({'error': '系统名称不能为空'}), 400
        if Session is None:
            return jsonify({'error': '数据库未连接'}), 503
        with Session() as session:
            for key, val in (('system_name', name), ('system_logo', logo)):
                row = session.query(SystemConfig).filter_by(config_key=key).first()
                if row:
                    row.config_value = val
                else:
                    session.add(SystemConfig(config_key=key, config_value=val))
            session.commit()
        return jsonify({'system_name': name, 'system_logo': logo, 'message': '保存成功'})
    except Exception as e:
        logger.warning(f"更新系统配置失败: {e}")
        return jsonify({'error': '保存失败'}), 500

# 前端静态文件路由
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_frontend(path):
    frontend_dist = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frontend', 'dist')
    if not path or not os.path.exists(os.path.join(frontend_dist, path)):
        response = send_from_directory(frontend_dist, 'index.html')
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
        return response
    resp = send_from_directory(frontend_dist, path)
    if '.' in path and any(path.endswith(ext) for ext in ('.js', '.css', '.woff2', '.woff', '.ttf')):
        resp.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
    else:
        resp.headers['Cache-Control'] = 'no-cache'
    return resp

if __name__ == '__main__':
    app.run(
        debug=os.getenv('FLASK_DEBUG', '0') == '1',
        host=os.getenv('FLASK_HOST', '0.0.0.0'),
        port=int(os.getenv('FLASK_PORT', '5000'))
    )
