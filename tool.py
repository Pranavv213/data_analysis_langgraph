import io
import os
from typing import Any, Dict, TypedDict, Literal
import matplotlib.pyplot as plt
import pandas as pd

# LangChain / LLM Imports
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama

# LangGraph Imports
from langgraph.graph import END, StateGraph

# ==========================================
# 1. Define the Graph State
# ==========================================
class PipelineState(TypedDict):
    file_path: str
    user_query: str       
    next_action: str      
    df: pd.DataFrame     
    cleaning_summary: str
    query_answer: str
    numerical_cols: list[str]

# ==========================================
# 2. Define the Graph Nodes
# ==========================================

def load_dataset(state: PipelineState) -> Dict[str, Any]:
    print("\n--- [Node 1] Loading Dataset ---")
    path = state["file_path"]
    
    if not os.path.exists(path):
        dummy_data = """brand,model,year,selling_price,kms_driven,rating
Honda,Civic,2018,15000,45000,4.5
Toyota,Corolla,2019,16500,32000,4.2
Honda,Accord,2020,18000,25000,4.7
Ford,Mustang,2021,35000,12000,4.8
Honda,CR-V,2017,14000,38000,3.9
Toyota,RAV4,2022,28000,8000,4.6
FakeCar,Outlier,2015,999999,500000,1.0"""
        df = pd.read_csv(io.StringIO(dummy_data))
        print("Using default fallback car dataset.")
    else:
        df = pd.read_csv(path)
    return {"df": df}


def clean_dataset(state: PipelineState) -> Dict[str, Any]:
    print("\n--- [Node 2] Cleaning Dataset & Removing Outliers ---")
    df = state["df"].copy()
    
    # Fill missing values
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].fillna(df[col].median())
        else:
            df[col] = df[col].fillna(df[col].mode()[0] if not df[col].mode().empty else "Unknown")
            
    # Outlier Removal (IQR Method)
    initial_rows = len(df)
    for col in df.select_dtypes(include=['number']).columns:
        Q1 = df[col].quantile(0.25)
        Q3 = df[col].quantile(0.75)
        IQR = Q3 - Q1
        df = df[(df[col] >= (Q1 - 1.5 * IQR)) & (df[col] <= (Q3 + 1.5 * IQR))]
        
    print(f"Removed {initial_rows - len(df)} outlier row(s).")
    return {"df": df}


def ask_questions(state: PipelineState) -> Dict[str, Any]:
    print("\n--- [Node 3] Conversational Q&A Loop ---")
    df = state["df"]
    
    query = input("\n💬 Ask a question about the dataset (or type 'exit' to save plots): ").strip()
    
    if query.lower() in ['exit', 'quit', 'q', 'no']:
        return {"next_action": "exit", "user_query": query}
        
    df_buffer = io.StringIO()
    df.info(buf=df_buffer)
    df_info_str = df_buffer.getvalue()
    sample_rows = df.head(3).to_string()
    
    prompt = ChatPromptTemplate.from_template(
        """You are a data analysis script writer. You must output ONLY valid Python code.
        Rules:
        1. Output your code wrapped inside a markdown block starting with ```python.
        2. The target DataFrame is already loaded and accessible as the variable `df`.
        3. Calculate the answer and store it as a string inside a variable named `result`.
        
        Structure: {df_info}
        Sample: {sample_rows}
        Question: {question}
        Python Code Response:"""
    )
    
    llm = ChatOllama(model="llama3.2:3b", temperature=0.0)
    chain = prompt | llm
    
    try:
        response = chain.invoke({"df_info": df_info_str, "sample_rows": sample_rows, "question": query})
        raw_code = response.content.split("```python")[-1].split("```")[0].strip()
        
        local_vars = {"df": df}
        exec(raw_code, {}, local_vars)
        answer_str = str(local_vars.get("result", "Result value missing."))
    except Exception as e:
        answer_str = f"Couldn't execute analysis logic: {str(e)}"

    print(f"🤖 Answer: {answer_str}")
    return {"query_answer": answer_str, "next_action": "continue", "user_query": query}


def generate_plots(state: PipelineState) -> Dict[str, Any]:
    print("\n--- [Node 4] Generating Multi-Row Dashboard & Saving File ---")
    df = state["df"].copy()
    
    # Enforce data types are completely numeric
    for col in df.columns:
        converted = pd.to_numeric(df[col], errors='coerce')
        if not converted.isna().all() and pd.api.types.is_numeric_dtype(converted):
            df[col] = converted

    numerical_cols = df.select_dtypes(include=['number']).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
    
    if not numerical_cols:
        print("❌ Error: No numerical data found.")
        return {"numerical_cols": []}

    num_histograms = len(numerical_cols)
    num_bottom_plots = 3  
    max_cols = max(num_histograms, num_bottom_plots)
    
    fig, axes = plt.subplots(2, max_cols, figsize=(4.5 * max_cols, 9.5))
    
    # ----------------------------------------
    # ROW 1: Histograms
    # ----------------------------------------
    for i in range(max_cols):
        ax = axes[0, i]
        if i < num_histograms:
            col = numerical_cols[i]
            df[col].hist(ax=ax, bins=8, grid=False, edgecolor='black', color='royalblue', alpha=0.7)
            ax.set_title(f'Histogram: {col}', fontsize=10, fontweight='bold')
            ax.set_ylabel('Frequency')
        else:
            ax.axis('off')
            
    # ----------------------------------------
    # ROW 2: Mixed Analysis Charts
    # ----------------------------------------
    # Plot 1: Categorical vs Numerical Bar Chart
    ax_bar1 = axes[1, 0]
    if categorical_cols and len(numerical_cols) >= 1:
        cat_col = categorical_cols[0]       
        num_target1 = numerical_cols[1] if len(numerical_cols) > 1 else numerical_cols[0] 
        grouped_cat = df.groupby(cat_col)[num_target1].mean().dropna().sort_values(ascending=True).tail(10)
        
        if not grouped_cat.empty:
            ax_bar1.barh(grouped_cat.index.astype(str), grouped_cat.values, edgecolor='black', color='darkorange', alpha=0.8)
            ax_bar1.set_title(f'Avg {num_target1} by {cat_col}', fontsize=10, fontweight='bold')
            ax_bar1.set_xlabel(f'Mean {num_target1}', fontsize=10)
            ax_bar1.set_ylabel(cat_col)
            ax_bar1.xaxis.set_visible(True)
            ax_bar1.tick_params(axis='x', which='both', bottom=True, labelbottom=True, labelsize=9)
        else:
            ax_bar1.text(0.5, 0.5, 'Empty Values', ha='center', va='center')
    else:
        ax_bar1.axis('off')

    # Plot 2: Numerical vs Numerical Bar Chart
    ax_bar2 = axes[1, 1]
    if len(numerical_cols) >= 2:
        num_group = numerical_cols[0]        
        num_target2 = numerical_cols[1]      
        grouped_num = df.groupby(num_group)[num_target2].mean().dropna().sort_values(ascending=True).tail(10)
        
        if not grouped_num.empty:
            ax_bar2.barh(grouped_num.index.astype(str), grouped_num.values, edgecolor='black', color='forestgreen', alpha=0.8)
            ax_bar2.set_title(f'Avg {num_target2} by {num_group}', fontsize=10, fontweight='bold')
            ax_bar2.set_xlabel(f'Mean {num_target2}', fontsize=10)
            ax_bar2.set_ylabel(num_group)
            ax_bar2.xaxis.set_visible(True)
            ax_bar2.tick_params(axis='x', which='both', bottom=True, labelbottom=True, labelsize=9)
        else:
            ax_bar2.text(0.5, 0.5, 'Empty Values', ha='center', va='center')
    else:
        ax_bar2.axis('off')

    # Plot 3: Scatter Plot
    ax_scatter = axes[1, 2]
    if len(numerical_cols) >= 3:
        x_scatter = numerical_cols[2] 
        y_scatter = numerical_cols[1] 
        
        ax_scatter.scatter(df[x_scatter], df[y_scatter], color='crimson', alpha=0.8, edgecolor='black', s=50)
        ax_scatter.set_title(f'Scatter: {y_scatter} vs {x_scatter}', fontsize=10, fontweight='bold')
        ax_scatter.set_xlabel(x_scatter, fontsize=10)
        ax_scatter.set_ylabel(y_scatter, fontsize=10)
        ax_scatter.grid(True, linestyle='--', alpha=0.5)
        ax_scatter.xaxis.set_visible(True)
        ax_scatter.tick_params(axis='x', which='both', bottom=True, labelbottom=True, labelsize=9)
    else:
        ax_scatter.axis('off')

    # Hide leftover empty cells
    for j in range(num_bottom_plots, max_cols):
        axes[1, j].axis('off')
        
    plt.subplots_adjust(hspace=0.4, wspace=0.35, bottom=0.15)
    
    # ==========================================
    # SAVE PIPELINE OUTPUT TO FILE
    # ==========================================
    output_filename = "dashboard_output.png"
    
    # bbox_inches='tight' stops labels from clipping at borders
    # dpi=300 scales the text elements sharply for modern displays
    plt.savefig(output_filename, bbox_inches='tight', dpi=300)
    print(f"💾 Dashboard visualization saved successfully to: '{os.path.abspath(output_filename)}'")
    
    plt.close(fig) # Memory cleanup
    return {"numerical_cols": numerical_cols}

# ==========================================
# 3. Router Function
# ==========================================
def router_decision(state: PipelineState) -> Literal["ask_questions", "generate_plots"]:
    if state.get("next_action") == "exit":
        return "generate_plots"
    return "ask_questions"

# ==========================================
# 4. Assemble the Cyclical Workflow Graph
# ==========================================
workflow = StateGraph(PipelineState)

workflow.add_node("load_dataset", load_dataset)
workflow.add_node("clean_dataset", clean_dataset)
workflow.add_node("ask_questions", ask_questions)
workflow.add_node("generate_plots", generate_plots)

workflow.set_entry_point("load_dataset")
workflow.add_edge("load_dataset", "clean_dataset")
workflow.add_edge("clean_dataset", "ask_questions")

workflow.add_conditional_edges(
    "ask_questions",
    router_decision,
    {
        "ask_questions": "ask_questions",       
        "generate_plots": "generate_plots" 
    }
)
workflow.add_edge("generate_plots", END)

app = workflow.compile()

# ==========================================
# 5. Run Loop Agent
# ==========================================
if __name__ == "__main__":
    inputs = {"file_path": "housing_dataset.csv"}
    print("Starting Pipeline Visualization File Export Engine...")
    app.invoke(inputs)