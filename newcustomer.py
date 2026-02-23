import streamlit as st
import openai
import re
import pandas as pd

def askGpt(prompt, apikey):
    client = openai.OpenAI(api_key=apikey)
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": "You are a professional B2B lead generation assistant."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.3
    )
    return response.choices[0].message.content

def extract_company_names(markdown_text: str):
    """
    Very simple parser for a Markdown table.
    Assumes first column is Company Name.
    """
    names = []
    lines = [l.strip() for l in markdown_text.splitlines() if l.strip()]
    # find table rows that look like: | a | b | c |
    for line in lines:
        if line.startswith("|") and line.endswith("|") and "---" not in line.lower():
            cols = [c.strip() for c in line.strip("|").split("|")]
            if cols and cols[0].lower() not in ["company name", "company", "name"]:
                # filter out header separator row etc.
                if cols[0] and cols[0] != "":
                    names.append(cols[0])
    return list(dict.fromkeys(names))  # unique preserve order


# ✅ 추가: Markdown table -> DataFrame (예쁘게 출력용)
def markdown_table_to_df(md: str):
    lines = [l.strip() for l in md.splitlines() if l.strip()]
    rows = []
    for line in lines:
        if line.startswith("|") and line.endswith("|") and "---" not in line:
            cols = [c.strip() for c in line.strip("|").split("|")]
            rows.append(cols)

    if len(rows) < 2:
        return None

    header = rows[0]
    data = rows[1:]

    # 행/열 길이가 깨지는 경우 방어 (LLM이 가끔 | 를 더 넣음)
    fixed = []
    for r in data:
        if len(r) < len(header):
            r = r + [""] * (len(header) - len(r))
        elif len(r) > len(header):
            r = r[:len(header)]
        fixed.append(r)

    return pd.DataFrame(fixed, columns=header)


def main():
    st.set_page_config(page_title="New customer")

    if "OPENAI_API" not in st.session_state:
        st.session_state["OPENAI_API"] = ""
    if "history" not in st.session_state:
        st.session_state["history"] = []  # list of {query, result, excluded_names}
    if "excluded_companies" not in st.session_state:
        st.session_state["excluded_companies"] = set()

    with st.sidebar:
        open_apikey = st.text_input(
            label="OPENAI API key",
            placeholder="Enter Your API Key",
            value="",
            type="password"
        )
        if open_apikey:
            st.session_state["OPENAI_API"] = open_apikey
        st.markdown("---")

        if st.button("🧹 Reset history & exclusions"):
            st.session_state["history"] = []
            st.session_state["excluded_companies"] = set()
            st.rerun()

    st.header("🙋🏻‍♀️ Searching new customer")
    st.markdown("---")

    col1 = st.columns(1)
    with col1[0]:
        country = st.text_input("Country", placeholder="Korea")
        market = st.text_input("Market", placeholder="Offshore, Maritime, Irrigation etc.")

    # 버튼 2개: 일반 검색 / 이전 제외 재검색
    c1, c2 = st.columns(2)
    search_btn = c1.button("Searching (new)")
    search_exclude_btn = c2.button("Searching (exclude previous)")

    if search_btn or search_exclude_btn:
        if not st.session_state["OPENAI_API"]:
            st.error("Please enter the OpenAI API key first")
            return

        excluded_list = sorted(list(st.session_state["excluded_companies"]))
        excluded_text = ""
        if search_exclude_btn and excluded_list:
            # 너무 길어지면 상위 N개만 전달
            top = excluded_list[:40]
            excluded_text = "\n\nExclude these companies (already shown before):\n- " + "\n- ".join(top)

        prompt = f"""
You are a B2B lead research assistant for an industrial filtration supplier.

Task:
Find 12 industrial companies in {country} operating in the {market} sector.

Requirements:
- Companies must be likely to PURCHASE and USE industrial filtration equipment.
- Must NOT be related to potable/drinking water.
- Websites MUST start with https:// (no "www." only, no plain domains).
- Do not add trailing punctuation after URLs.

Output format:
Return a table with:
1) Company Name
2) Official Website
4) Location
5) industry
6) linked in Website
Return ONLY a valid Markdown table (no extra text).
Columns:
| Company Name | Official Website | Location | Industry | LinkedIn Website |
{excluded_text}
"""

        result = askGpt(prompt, st.session_state["OPENAI_API"])

        st.markdown("### Latest result")

        # ✅ 변경: markdown 출력 대신 dataframe로 예쁘게
        df = markdown_table_to_df(result)
        if df is not None:
            st.dataframe(
                df,
                use_container_width=True,
                height=520,
                hide_index=True,
                column_config={
                        "Official Website": st.column_config.LinkColumn(
                            "Official Website",
                            help="Click to open website"
                    ),
                        "LinkedIn Website": st.column_config.LinkColumn(
                            "LinkedIn Website",
                            help="Click to open LinkedIn"
        ),
    }
            )
        else:
            # 테이블 파싱 실패 시 fallback
            st.markdown(result)

        # 회사명 추출해서 제외 목록에 추가
        new_names = extract_company_names(result)
        for n in new_names:
            st.session_state["excluded_companies"].add(n)

        # 히스토리 저장
        st.session_state["history"].append({
            "query": {"country": country, "market": market, "excluded_count": len(excluded_list)},
            "result": result,
            "added_companies": new_names
        })

    # 히스토리 표시: 예전 결과도 다시 볼 수 있게
    if st.session_state["history"]:
        st.markdown("---")
        st.markdown("## Search history")

        # 최근 결과부터 보여주기
        for i, item in enumerate(reversed(st.session_state["history"]), start=1):
            q = item["query"]
            title = f"{i}) {q['country']} / {q['market']} (excluded: {q['excluded_count']})"
            with st.expander(title, expanded=False):
                #기존처럼 원본 마크다운 유지
                st.markdown(item["result"])
                if item["added_companies"]:
                    st.caption(
                        f"Added companies: {', '.join(item['added_companies'][:12])}"
                        + (" ..." if len(item["added_companies"]) > 12 else "")
                    )


if __name__ == "__main__":
    main()