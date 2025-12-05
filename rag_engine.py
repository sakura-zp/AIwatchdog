# -*- coding: utf-8 -*-
"""
RAG引擎模块 - 基于ChromaDB实现监控记录的向量存储与检索
"""

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from typing import List, Dict
import logging
from datetime import datetime

class RAGEngine:
    def __init__(self, persist_directory="./chroma_db", collection_name="monitor_records"):
        """初始化RAG引擎
        
        Args:
            persist_directory: 本地存储路径
            collection_name: 集合名称
        """
        logging.info("🚀 初始化RAG引擎...")
        
        # 初始化ChromaDB客户端
        self.client = chromadb.PersistentClient(
            path=persist_directory,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # 初始化中文Embedding模型
        logging.info("📥 加载中文Embedding模型...")
        self.embedding_model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        
        # 创建或获取集合
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"description": "视频监控记录向量数据库"}
        )
        
        logging.info(f"✅ RAG引擎初始化成功，当前记录数: {self.collection.count()}")
    
    def add_record(self, text: str, timestamp: str, metadata: Dict = None):
        """添加监控记录
        
        Args:
            text: 监控描述文本（格式：时间：描述内容）
            timestamp: 时间戳（用作唯一ID）
            metadata: 额外元数据（如视频文件名、告警级别等）
        """
        try:
            # 生成向量
            embedding = self.embedding_model.encode([text])[0].tolist()
            
            # 准备元数据
            meta = metadata or {}
            meta['timestamp'] = timestamp
            meta['added_at'] = datetime.now().isoformat()
            
            # 插入数据库
            self.collection.add(
                embeddings=[embedding],
                documents=[text],
                metadatas=[meta],
                ids=[timestamp.replace(":", "-").replace(" ", "_")]  # ID不能包含特殊字符
            )
            
            logging.debug(f"📝 已添加记录: {timestamp}")
            
        except Exception as e:
            logging.error(f"❌ 添加记录失败: {str(e)}")
    
    def search(self, query: str, top_k: int = 3) -> List[Dict]:
        """语义搜索监控记录
        
        Args:
            query: 用户问题
            top_k: 返回最相关的K条记录
            
        Returns:
            List[Dict]: 包含文本、元数据、相似度的字典列表
        """
        try:
            # 生成查询向量
            query_embedding = self.embedding_model.encode([query])[0].tolist()
            
            # 向量检索
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k
            )
            
            # 格式化结果
            records = []
            if results['documents'] and len(results['documents'][0]) > 0:
                for i in range(len(results['documents'][0])):
                    records.append({
                        'text': results['documents'][0][i],
                        'metadata': results['metadatas'][0][i],
                        'distance': results['distances'][0][i],
                        'similarity': 1 - results['distances'][0][i]  # 转换为相似度
                    })
            
            logging.info(f"🔍 检索到 {len(records)} 条相关记录")
            return records
            
        except Exception as e:
            logging.error(f"❌ 检索失败: {str(e)}")
            return []
    
    def get_all_records_count(self) -> int:
        """获取数据库中的总记录数"""
        return self.collection.count()
    
    def clear_old_records(self, keep_days: int = 7):
        """清理N天前的旧记录（可选功能）
        
        Args:
            keep_days: 保留最近N天的数据
        """
        # TODO: 实现按时间清理逻辑
        pass


# 全局单例
_rag_instance = None

def get_rag_engine():
    """获取RAG引擎单例"""
    global _rag_instance
    if _rag_instance is None:
        _rag_instance = RAGEngine()
    return _rag_instance
