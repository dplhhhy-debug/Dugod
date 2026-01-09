import os
from typing import Optional, List

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from supabase import Client, create_client


@st.cache_resource
def get_supabase_client() -> Client:
    """
    从 .env 读取 Supabase 配置并创建客户端。

    需要的环境变量：
      - SUPABASE_URL
      - SUPABASE_KEY
    """
    load_dotenv()  # 从 .env 加载环境变量

    url = os.getenv("SUPABASE_URL")
    anon_key = os.getenv("SUPABASE_KEY")

    if not url or not anon_key:
        st.error(
            "未找到 Supabase 配置，请在项目根目录的 `.env` 中设置 "
            "`SUPABASE_URL` 和 `SUPABASE_KEY`。"
        )
        st.stop()

    return create_client(url, anon_key)


def fetch_table_as_df(client: Client, table_name: str, columns: Optional[List[str]] = None) -> pd.DataFrame:
    """
    通用方法：从 Supabase 表中读取数据为 DataFrame。
    """
    try:
        query = client.table(table_name).select("*" if columns is None else ",".join(columns))
        resp = query.execute()
    except Exception as exc:
        st.error(f"读取表 `{table_name}` 失败：{exc}")
        return pd.DataFrame()

    if getattr(resp, "error", None):
        st.error(f"读取表 `{table_name}` 出错：{resp.error}")
        return pd.DataFrame()

    data = getattr(resp, "data", None) or []
    if not data:
        return pd.DataFrame()

    return pd.DataFrame(data)


def render_inventory_tab(client: Client) -> None:
    """
    Tab1：库存管理，展示 products 表。
    """
    st.subheader("📦 库存管理（Products）")

    df_products = fetch_table_as_df(client, "products")

    if df_products.empty:
        st.info("当前还没有商品数据，请先在 Supabase 中插入一些 products 记录。")
        return

    # 友好展示：将常用字段提前
    preferred_order = [
        "sku",
        "name",
        "current_stock",
        "cost_price",
        "selling_price",
        "supplier_id",
        "created_at",
        "updated_at",
        "id",
    ]
    cols = [c for c in preferred_order if c in df_products.columns] + [
        c for c in df_products.columns if c not in preferred_order
    ]
    df_products = df_products[cols]

    st.dataframe(
        df_products,
        use_container_width=True,
        hide_index=True,
    )


def render_finance_tab(client: Client) -> None:
    """
    Tab2：财务报表，从 orders 表读取营收数据并绘制柱状图。
    按 product_name 分组，计算 income 总和，并绘制 bar chart。
    """
    st.subheader("💰 财务报表（Orders 营收）")

    df_orders = fetch_table_as_df(client, "orders")

    if df_orders.empty:
        st.info("当前还没有订单数据，请先在 Supabase 的 `orders` 表中插入一些记录。")
        return

    required_cols = ["product_name", "income"]
    missing_cols = [c for c in required_cols if c not in df_orders.columns]
    if missing_cols:
        st.warning(
            f"无法绘制图表，因为缺少字段：{', '.join(missing_cols)}。\n\n"
            "请确保 orders 表中有 `product_name` 和 `income` 字段。"
        )
        st.write("当前表结构：", df_orders.head())
        return

    # 按 product_name 分组并计算 income 总和
    revenue_by_product = (
        df_orders.groupby("product_name")["income"]
        .sum()
        .reset_index()
        .sort_values(by="income", ascending=False)
    )

    st.markdown("**按商品名称汇总收入（Bar Chart）**")
    # 明确指定 x/y
    st.bar_chart(
        data=revenue_by_product,
        x="product_name",
        y="income",
        use_container_width=True,
    )

    with st.expander("查看明细数据（orders 原始数据）"):
        st.dataframe(df_orders, use_container_width=True)


def main() -> None:
    st.set_page_config(
        page_title="ProfitTwin 智能库存系统",
        page_icon="📊",
        layout="wide",
    )

    st.title("ProfitTwin 智能库存系统")
    st.caption("基于 Supabase 的电商利润与库存管理 Demo")

    client = get_supabase_client()

    tab1, tab2 = st.tabs(["库存管理", "财务报表"])

    with tab1:
        render_inventory_tab(client)

    with tab2:
        render_finance_tab(client)


if __name__ == "__main__":
    main()