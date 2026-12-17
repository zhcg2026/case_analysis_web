# -*- coding: utf-8 -*-
"""CMS路由模块 - 文章管理、分类管理"""
import datetime
from flask import request, jsonify
import logging
from helpers import protected, admin_required, generate_slug
logger = logging.getLogger(__name__)

def register_cms_routes(app, Session, Category, Article, PlatformEvent=None, admin_required=admin_required):
    """注册CMS相关路由"""
    
    # ==================== 分类路由 ====================

    @app.route('/api/categories', methods=['GET'])
    @protected
    def get_categories():
        session = Session()
        try:
            categories = session.query(Category).order_by(Category.order).all()
            categories_list = []
            for category in categories:
                categories_list.append({
                    'id': category.id,
                    'name': category.name,
                    'slug': category.slug,
                    'description': category.description,
                    'order': category.order,
                    'created_at': category.created_at.strftime('%Y-%m-%d %H:%M:%S') if category.created_at else None,
                    'updated_at': category.updated_at.strftime('%Y-%m-%d %H:%M:%S') if category.updated_at else None
                })
            session.commit()
            return jsonify({'categories': categories_list}), 200
        except Exception as e:
            session.rollback()
            logging.exception('Error in get_categories')
            return jsonify({'error': '操作失败'}), 500
        finally:
            session.close()

    @app.route('/api/categories', methods=['POST'])
    @protected
    def create_category():
        session = Session()
        try:
            data = request.get_json()
            name = data.get('name', '').strip()
            if not name:
                return jsonify({'error': '栏目名称不能为空'}), 400

            slug = generate_slug(name)
            existing = session.query(Category).filter_by(slug=slug).first()
            if existing:
                slug = slug + '-' + str(int(datetime.datetime.now().timestamp()))

            max_order = session.query(Category.order).order_by(Category.order.desc()).first()
            new_order = (max_order[0] + 1) if max_order else 0

            category = Category(
                name=name,
                slug=slug,
                description=data.get('description', ''),
                order=new_order
            )
            session.add(category)
            session.commit()

            return jsonify({'id': category.id, 'name': category.name, 'message': '创建成功'}), 201
        except Exception as e:
            session.rollback()
            logging.exception('Error in create_category')
            return jsonify({'error': '创建失败'}), 500
        finally:
            session.close()

    @app.route('/api/categories/<int:id>', methods=['PUT'])
    @protected
    def update_category(id):
        session = Session()
        try:
            category = session.query(Category).filter_by(id=id).first()
            if not category:
                return jsonify({'error': '栏目不存在'}), 404

            data = request.get_json()
            if 'name' in data:
                category.name = data['name'].strip()
            if 'description' in data:
                category.description = data['description']
            if 'order' in data:
                category.order = data['order']

            session.commit()
            return jsonify({'message': '更新成功'}), 200
        except Exception as e:
            session.rollback()
            logging.exception('Error in update_category')
            return jsonify({'error': '更新失败'}), 500
        finally:
            session.close()

    @app.route('/api/categories/<int:id>', methods=['DELETE'])
    @protected
    def delete_category(id):
        session = Session()
        try:
            category = session.query(Category).filter_by(id=id).first()
            if not category:
                return jsonify({'error': '栏目不存在'}), 404

            article_count = session.query(Article).filter_by(category_id=id).count()
            if article_count > 0:
                return jsonify({'error': f'该栏目下有 {article_count} 篇文章，无法删除'}), 400

            session.delete(category)
            session.commit()
            return jsonify({'message': '删除成功'}), 200
        except Exception as e:
            session.rollback()
            logging.exception('Error in delete_category')
            return jsonify({'error': '删除失败'}), 500
        finally:
            session.close()

    @app.route('/api/categories/reorder', methods=['PUT'])
    @protected
    def reorder_categories():
        session = Session()
        try:
            data = request.get_json()
            items = data.get('items')
            if not items or not isinstance(items, list):
                return jsonify({'error': '参数无效'}), 400

            for item in items:
                cat_id = item.get('id')
                new_order = item.get('order')
                if cat_id is None or new_order is None:
                    continue
                category = session.query(Category).filter_by(id=cat_id).first()
                if category:
                    category.order = new_order

            session.commit()
            return jsonify({'message': '排序更新成功'}), 200
        except Exception as e:
            session.rollback()
            logging.exception('Error in reorder_categories')
            return jsonify({'error': '排序更新失败'}), 500
        finally:
            session.close()

    # ==================== 文章路由 ====================
    
    @app.route('/api/articles', methods=['GET'])
    @protected
    def get_articles():
        # 创建新的session实例
        session = Session()
        try:
            # 获取查询参数
            page = request.args.get('page', 1, type=int)
            per_page = request.args.get('per_page', 10, type=int)
            category_id = request.args.get('category_id', type=int)
            status = request.args.get('status')
            include_drafts = request.args.get('include_drafts', 'false').lower() == 'true'

            # 构建查询
            query = session.query(Article)

            # 应用筛选条件
            if category_id:
                query = query.filter_by(category_id=category_id)
            if status:
                query = query.filter_by(status=status)
            elif not include_drafts:
                # 如果没有指定状态且不包含草稿，只获取已发布的
                query = query.filter_by(status='published')

            # 计算总数
            total = query.count()

            # 分页
            articles = query.order_by(Article.created_at.desc()).offset((page-1)*per_page).limit(per_page).all()

            # 转换为字典列表
            articles_list = []
            for article in articles:
                try:
                    article_dict = {
                        'id': article.id,
                        'title': article.title,
                        'slug': article.slug,
                        'summary': article.summary,
                        'category_id': article.category_id,
                        'author_id': article.author_id,
                        'status': article.status,
                        'view_count': article.view_count,
                        'created_at': article.created_at.strftime('%Y-%m-%d %H:%M:%S') if article.created_at else None,
                        'updated_at': article.updated_at.strftime('%Y-%m-%d %H:%M:%S') if article.updated_at else None,
                        'published_at': article.published_at.strftime('%Y-%m-%d %H:%M:%S') if article.published_at else None
                    }
                    # 尝试获取file_path字段，如果不存在则跳过
                    try:
                        article_dict['file_path'] = article.file_path
                    except AttributeError:
                        article_dict['file_path'] = None
                    # 尝试获取video_path字段，如果不存在则跳过
                    try:
                        article_dict['video_path'] = article.video_path
                    except AttributeError:
                        article_dict['video_path'] = None
                    articles_list.append(article_dict)
                except Exception as article_error:
                    logging.warning(f"Error processing article {article.id}: {str(article_error)}")
                    continue

            session.commit()
            return jsonify({
                'articles': articles_list,
                'total': total,
                'page': page,
                'per_page': per_page,
                'pages': (total + per_page - 1) // per_page
            }), 200
        except Exception as e:
            session.rollback()
            logging.exception("Error in get_articles")
            return jsonify({"error": "操作失败，请稍后重试"}), 500
        finally:
            session.close()

    # 获取单个文章详情
    @app.route('/api/articles/<int:id>', methods=['GET'])
    @protected
    def get_article_detail(id):
        session = Session()
        try:
            article = session.query(Article).filter_by(id=id).first()
            if not article:
                return jsonify({'error': '文章不存在'}), 404

            # 增加阅读计数
            article.view_count = (article.view_count or 0) + 1
            session.commit()

            article_dict = {
                'id': article.id,
                'title': article.title,
                'slug': article.slug,
                'content': article.content,
                'summary': article.summary,
                'category_id': article.category_id,
                'author_id': article.author_id,
                'status': article.status,
                'view_count': article.view_count,
                'file_path': article.file_path,
                'video_path': article.video_path,
                'created_at': article.created_at.strftime('%Y-%m-%d %H:%M:%S') if article.created_at else None,
                'updated_at': article.updated_at.strftime('%Y-%m-%d %H:%M:%S') if article.updated_at else None,
                'published_at': article.published_at.strftime('%Y-%m-%d %H:%M:%S') if article.published_at else None
            }

            return jsonify(article_dict), 200
        except Exception as e:
            session.rollback()
            logging.exception("Error in get_article_detail")
            return jsonify({"error": "操作失败，请稍后重试"}), 500
        finally:
            session.close()

    # 创建文章
    @app.route('/api/articles', methods=['POST'])
    @protected
    def create_article():
        session = Session()
        try:
            data = request.get_json()
            title = data.get('title', '').strip()
            category_id = data.get('category_id')
            content = data.get('content', '')
            summary = data.get('summary', '')
            status = data.get('status', 'draft')
            file_path = data.get('file_path', '')
            video_path = data.get('video_path', '')

            if not title:
                return jsonify({'error': '标题不能为空'}), 400
            if not category_id:
                return jsonify({'error': '请选择栏目'}), 400

            slug = generate_slug(title)
            # 确保slug唯一
            existing = session.query(Article).filter_by(slug=slug).first()
            if existing:
                slug = slug + '-' + str(int(datetime.datetime.now().timestamp()))

            article = Article(
                title=title,
                slug=slug,
                content=content,
                summary=summary,
                category_id=category_id,
                author_id=request.user_id,
                status=status,
                file_path=file_path,
                video_path=video_path,
                published_at=datetime.datetime.now() if status == 'published' else None
            )
            session.add(article)
            session.commit()

            return jsonify({
                'id': article.id,
                'title': article.title,
                'message': '创建成功'
            }), 201
        except Exception as e:
            session.rollback()
            logging.exception("Error in create_article")
            return jsonify({"error": "操作失败，请稍后重试"}), 500
        finally:
            session.close()

    # 更新文章
    @app.route('/api/articles/<int:id>', methods=['PUT'])
    @protected
    def update_article(id):
        session = Session()
        try:
            article = session.query(Article).filter_by(id=id).first()
            if not article:
                return jsonify({'error': '文章不存在'}), 404

            data = request.get_json()
            title = data.get('title', '').strip()
            category_id = data.get('category_id')
            content = data.get('content', '')
            summary = data.get('summary', '')
            status = data.get('status', 'draft')
            file_path = data.get('file_path', '')
            video_path = data.get('video_path', '')

            if title:
                article.title = title
            if category_id:
                article.category_id = category_id
            if content is not None:
                article.content = content
            if summary is not None:
                article.summary = summary
            if status:
                article.status = status
                if status == 'published' and not article.published_at:
                    article.published_at = datetime.datetime.now()
            if file_path is not None:
                article.file_path = file_path
            if video_path is not None:
                article.video_path = video_path

            session.commit()

            return jsonify({
                'id': article.id,
                'title': article.title,
                'message': '更新成功'
            }), 200
        except Exception as e:
            session.rollback()
            logging.exception("Error in update_article")
            return jsonify({"error": "操作失败，请稍后重试"}), 500
        finally:
            session.close()

    # 删除文章
    @app.route('/api/articles/<int:id>', methods=['DELETE'])
    @protected
    def delete_article(id):
        session = Session()
        try:
            article = session.query(Article).filter_by(id=id).first()
            if not article:
                return jsonify({'error': '文章不存在'}), 404

            session.delete(article)
            session.commit()

            return jsonify({'message': '删除成功'}), 200
        except Exception as e:
            session.rollback()
            logging.exception("Error in delete_article")
            return jsonify({"error": "操作失败，请稍后重试"}), 500
        finally:
            session.close()

    # 首页栏目接口
    NOTICE_SLUGS = {'通知公告', 'notice', 'notices', 'home-notice'}

    def _is_notice_category(cat):
        slug = (cat.slug or '').strip().lower()
        name = (cat.name or '').strip()
        return name == '通知公告' or slug in NOTICE_SLUGS or '通知公告' in name

    @app.route('/api/cms/home-columns', methods=['GET'])
    @protected
    def get_home_columns():
        session = Session()
        try:
            # 获取所有栏目（通知公告走轮播条，不作为独立栏目块）
            categories = session.query(Category).order_by(Category.order).all()

            result = []
            for cat in categories:
                if _is_notice_category(cat):
                    continue
                # 获取该栏目下最新的5篇已发布文章
                articles = session.query(Article).filter_by(
                    category_id=cat.id,
                    status='published'
                ).order_by(Article.created_at.desc()).limit(5).all()

                articles_list = []
                for article in articles:
                    articles_list.append({
                        'id': article.id,
                        'title': article.title,
                        'summary': article.summary,
                        'view_count': article.view_count,
                        'file_path': article.file_path,
                        'created_at': article.created_at.strftime('%Y-%m-%d %H:%M:%S') if article.created_at else None
                    })

                result.append({
                    'id': cat.id,
                    'name': cat.name,
                    'slug': cat.slug,
                    'description': cat.description,
                    'articles': articles_list
                })

            session.commit()
            return jsonify(result), 200
        except Exception as e:
            session.rollback()
            logging.exception("Error in get_home_columns")
            return jsonify({"error": "操作失败，请稍后重试"}), 500
        finally:
            session.close()

    @app.route('/api/cms/home-notices', methods=['GET'])
    @protected
    def get_home_notices():
        """首页通知公告轮播：栏目「通知公告」下已发布文章（最多 10 条）"""
        session = Session()
        try:
            cat = None
            for slug in ('通知公告', 'notice', 'notices'):
                cat = session.query(Category).filter_by(slug=slug).first()
                if cat:
                    break
            if not cat:
                cat = session.query(Category).filter_by(name='通知公告').first()
            if not cat:
                # 自动建栏目，便于管理员直接发文
                cat = Category(name='通知公告', slug='通知公告', description='首页通知公告轮播（不作为独立栏目块展示）', order=0)
                session.add(cat)
                session.flush()

            articles = session.query(Article).filter_by(
                category_id=cat.id,
                status='published'
            ).order_by(Article.created_at.desc()).limit(10).all()

            items = [{
                'id': a.id,
                'title': a.title,
                'summary': a.summary,
                'file_path': a.file_path,
                'created_at': a.created_at.strftime('%Y-%m-%d %H:%M:%S') if a.created_at else None,
                'url': f'/article/{a.id}',
            } for a in articles]

            session.commit()
            return jsonify({'success': True, 'category_id': cat.id, 'notices': items}), 200
        except Exception as e:
            session.rollback()
            logging.exception("Error in get_home_notices")
            return jsonify({'error': '操作失败，请稍后重试'}), 500
        finally:
            session.close()

    # ==================== 平台大事记 ====================
    def _event_dict(row):
        return {
            'id': row.id,
            'event_time': row.event_time,
            'content': row.content,
            'sort_key': row.sort_key,
            'visible': bool(row.visible),
            'created_at': row.created_at.strftime('%Y-%m-%d %H:%M:%S') if row.created_at else None,
            'updated_at': row.updated_at.strftime('%Y-%m-%d %H:%M:%S') if row.updated_at else None,
        }

    def _clean_event(data):
        event_time = (data.get('event_time') or '').strip()
        content = (data.get('content') or '').strip()
        if not event_time:
            return None, '时间不能为空'
        if not content:
            return None, '事件内容不能为空'
        try:
            sort_key = int(data.get('sort_key') or 0)
        except (TypeError, ValueError):
            return None, '排序值必须是数字'
        if sort_key < 0 or sort_key > 99999999:
            return None, '排序值范围无效'
        return {
            'event_time': event_time[:100],
            'content': content,
            'sort_key': sort_key,
            'visible': 1 if data.get('visible', True) else 0,
        }, None

    def _event_query(session, include_hidden=False):
        query = session.query(PlatformEvent)
        if not include_hidden:
            query = query.filter(PlatformEvent.visible == 1)
        keyword = (request.args.get('keyword') or '').strip()
        year = (request.args.get('year') or '').strip()
        if keyword:
            like = f'%{keyword}%'
            query = query.filter(PlatformEvent.content.like(like) | PlatformEvent.event_time.like(like))
        if year and year.isdigit():
            query = query.filter(PlatformEvent.event_time.like(f'{year}%'))
        return query

    @app.route('/api/platform-events', methods=['GET'])
    @protected
    def platform_event_list():
        if PlatformEvent is None:
            return jsonify({'error': '功能未配置'}), 503
        try:
            with Session() as session:
                rows = _event_query(session).order_by(PlatformEvent.sort_key.desc(), PlatformEvent.id.desc()).all()
                return jsonify({'events': [_event_dict(row) for row in rows], 'total': len(rows)})
        except Exception:
            logging.exception('Error in platform_event_list')
            return jsonify({'error': '获取大事记失败'}), 500

    @app.route('/api/admin/platform-events', methods=['GET'])
    @admin_required
    def platform_event_admin_list():
        if PlatformEvent is None:
            return jsonify({'error': '功能未配置'}), 503
        try:
            with Session() as session:
                rows = _event_query(session, include_hidden=True).order_by(
                    PlatformEvent.sort_key.desc(), PlatformEvent.id.desc()).all()
                return jsonify({'events': [_event_dict(row) for row in rows], 'total': len(rows)})
        except Exception:
            logging.exception('Error in platform_event_admin_list')
            return jsonify({'error': '获取大事记失败'}), 500

    @app.route('/api/admin/platform-events', methods=['POST'])
    @admin_required
    def platform_event_create():
        if PlatformEvent is None:
            return jsonify({'error': '功能未配置'}), 503
        fields, err = _clean_event(request.get_json(silent=True) or {})
        if err:
            return jsonify({'error': err}), 400
        try:
            with Session() as session:
                row = PlatformEvent(**fields, created_by=getattr(request, 'user_id', None))
                session.add(row)
                session.commit()
                return jsonify({'message': '添加成功', 'event': _event_dict(row)}), 201
        except Exception:
            logging.exception('Error in platform_event_create')
            return jsonify({'error': '添加大事记失败'}), 500

    @app.route('/api/admin/platform-events/<int:event_id>', methods=['PUT'])
    @admin_required
    def platform_event_update(event_id):
        if PlatformEvent is None:
            return jsonify({'error': '功能未配置'}), 503
        fields, err = _clean_event(request.get_json(silent=True) or {})
        if err:
            return jsonify({'error': err}), 400
        try:
            with Session() as session:
                row = session.query(PlatformEvent).filter_by(id=event_id).first()
                if not row:
                    return jsonify({'error': '大事记不存在'}), 404
                for key, value in fields.items():
                    setattr(row, key, value)
                session.commit()
                return jsonify({'message': '更新成功', 'event': _event_dict(row)})
        except Exception:
            logging.exception('Error in platform_event_update')
            return jsonify({'error': '更新大事记失败'}), 500

    @app.route('/api/admin/platform-events/<int:event_id>', methods=['DELETE'])
    @admin_required
    def platform_event_delete(event_id):
        if PlatformEvent is None:
            return jsonify({'error': '功能未配置'}), 503
        try:
            with Session() as session:
                row = session.query(PlatformEvent).filter_by(id=event_id).first()
                if not row:
                    return jsonify({'error': '大事记不存在'}), 404
                session.delete(row)
                session.commit()
                return jsonify({'message': '删除成功'})
        except Exception:
            logging.exception('Error in platform_event_delete')
            return jsonify({'error': '删除大事记失败'}), 500
