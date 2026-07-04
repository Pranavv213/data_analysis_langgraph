import io
import os
import uuid
import re
from typing import Any, Dict, TypedDict
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from langgraph.graph import END, StateGraph

app = FastAPI()

# Storage directory for active data sessions and images
UPLOAD_DIR = "./server_storage"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Graph State Management
class PipelineState(TypedDict):
    file_path: str
    user_query: str       
    next_action: str      
    df: pd.DataFrame     
    query_answer: str
    session_id: str

# Active graph runners dictionary tracked by session ID
sessions: Dict[str, pd.DataFrame] = {}

# ==========================================
# Core Processing Engines (Nodes)
# ==========================================
def convert_numerical_strings(df: pd.DataFrame) -> pd.DataFrame:
    """Convert string columns that look like numbers to float"""
    df = df.copy()
    
    for col in df.columns:
        # Skip if column is already numeric
        if pd.api.types.is_numeric_dtype(df[col]):
            continue
            
        # Try to convert to numeric
        try:
            # Remove any currency symbols, commas, etc.
            cleaned_col = df[col].astype(str).str.replace(r'[^\d.\-]', '', regex=True)
            cleaned_col = cleaned_col.replace('', np.nan)
            
            # Try to convert to numeric
            converted = pd.to_numeric(cleaned_col, errors='coerce')
            
            # If more than 80% of values can be converted, treat as numeric
            if converted.notna().sum() / len(df) > 0.8:
                df[col] = converted
                # Convert to float
                df[col] = df[col].astype(float)
        except:
            # If conversion fails, keep as is (categorical)
            pass
    
    return df

def clean_and_format(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and format the dataframe with safeguards"""
    df = df.copy()
    
    # Check if dataframe is empty
    if df.empty:
        return df
    
    # First, convert string columns that look numerical to float
    df = convert_numerical_strings(df)
    
    # Now handle missing values
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            # Use median, but if all values are NaN, fill with 0
            if df[col].isna().all():
                df[col] = df[col].fillna(0)
            else:
                df[col] = df[col].fillna(df[col].median())
        else:
            # For categorical columns, fill with mode or "Unknown"
            mode_val = df[col].mode()
            if not mode_val.empty:
                df[col] = df[col].fillna(mode_val[0])
            else:
                df[col] = df[col].fillna("Unknown")
    
    # IQR Outlier filter (only for numeric columns, with safeguards)
    for col in df.select_dtypes(include=['number']).columns:
        # Skip if column has too few unique values or all values are the same
        if df[col].nunique() < 2:
            continue
            
        Q1 = df[col].quantile(0.25)
        Q3 = df[col].quantile(0.75)
        IQR = Q3 - Q1
        
        # If IQR is 0, skip outlier removal for this column
        if IQR == 0:
            continue
            
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR
        
        # Only remove outliers if we won't lose too many rows
        mask = (df[col] >= lower_bound) & (df[col] <= upper_bound)
        if mask.sum() >= len(df) * 0.5:  # Keep at least 50% of data
            df = df[mask]
        else:
            # If removing outliers would remove too much data, skip
            continue
    
    # If dataframe becomes empty after cleaning, return original with warning
    if df.empty:
        # Return a small sample of the original data
        return df.head(10) if not df.empty else df
    
    return df

def get_column_info(df: pd.DataFrame) -> str:
    """Generate a summary of column information"""
    if df.empty:
        return "The dataset is empty. No columns available."
    
    info_lines = []
    info_lines.append(f"Dataset has {len(df)} rows and {len(df.columns)} columns.")
    info_lines.append("\nColumn details:")
    
    for col in df.columns:
        dtype = df[col].dtype
        num_unique = df[col].nunique()
        num_null = df[col].isnull().sum()
        sample_values = df[col].head(3).tolist()
        
        info_lines.append(f"\n- {col}:")
        info_lines.append(f"  Type: {dtype}")
        info_lines.append(f"  Unique values: {num_unique}")
        info_lines.append(f"  Null values: {num_null}")
        info_lines.append(f"  Sample: {sample_values}")
        
        if pd.api.types.is_numeric_dtype(df[col]):
            if not df[col].isna().all():
                info_lines.append(f"  Min: {df[col].min():.2f}")
                info_lines.append(f"  Max: {df[col].max():.2f}")
                info_lines.append(f"  Mean: {df[col].mean():.2f}")
            else:
                info_lines.append(f"  All values are NaN")
    
    return "\n".join(info_lines)

def ask_questions(state: PipelineState) -> Dict[str, Any]:
    df = state["df"]
    query = state["user_query"]
    
    # Check if dataframe is empty
    if df.empty:
        return {
            "query_answer": "The dataset is empty. Please upload a valid CSV file with data.",
            "next_action": "END"
        }
    
    # Check for plot triggers first
    if query.lower() in ['exit', 'quit', 'q', 'plot', 'plots', 'graph']:
        return {"next_action": "generate_plots", "query_answer": "Generating your dashboard plots now!"}
    
    # Special handling for column list query
    if any(word in query.lower() for word in ['columns', 'column list', 'what columns', 'all columns']):
        column_list = df.columns.tolist()
        column_info = get_column_info(df)
        return {
            "query_answer": f"Here are all the columns in your dataset:\n\n{column_info}",
            "next_action": "END"
        }
    
    # Create the prompt with ALL required variables
    prompt = ChatPromptTemplate.from_template(
        """You are a data analyst with DIRECT ACCESS to a pandas DataFrame called 'df'. 
Your job is to ANALYZE and ANSWER questions by COMPUTING actual results.

IMPORTANT RULES:
1. NEVER show Python code, steps, or methodology
2. ALWAYS provide the FINAL ANSWER with actual numbers/values
3. If asked for a calculation, COMPUTE IT and give the result
4. If asked for a summary, give the SUMMARY, not the code to generate it
5. Be CONCISE and DIRECT - 1-2 sentences maximum for simple questions

DataFrame Context:
- Shape: {shape}
- Columns: {columns}
- Data Types: {dtypes}
- Sample Data (first 5 rows): 
{sample_data}
- Statistical Summary (for numerical columns):
{stats_summary}
- Missing Values: {missing_values}

Question: {question}

YOUR ANSWER (provide the actual result, not code or steps):"""
    )
    
    llm = ChatOllama(model="llama3.2:3b", temperature=0.0)
    chain = prompt | llm
    
    try:
        # Prepare ALL required context variables
        columns_str = ", ".join(df.columns.tolist())
        dtypes_str = ", ".join([f"{col}: {dtype}" for col, dtype in df.dtypes.items()])
        shape_str = f"{df.shape[0]} rows, {df.shape[1]} columns"
        
        # Get sample data
        sample_data_str = df.head(5).to_string()
        
        # Get statistical summary for numerical columns
        numeric_cols = df.select_dtypes(include=['float64', 'int64']).columns
        if len(numeric_cols) > 0:
            stats_summary_str = df[numeric_cols].describe().to_string()
        else:
            stats_summary_str = "No numerical columns found in the dataset."
        
        # Get missing values
        missing = df.isnull().sum()
        if missing.sum() > 0:
            missing_values_str = missing[missing > 0].to_string()
        else:
            missing_values_str = "No missing values found in any column."
        
        # Invoke with ALL required variables
        response = chain.invoke({
            "shape": shape_str,
            "columns": columns_str,
            "dtypes": dtypes_str,
            "sample_data": sample_data_str,
            "stats_summary": stats_summary_str,
            "missing_values": missing_values_str,
            "question": query
        })
        
        # Get the response content
        answer_str = response.content.strip()
        
        # Clean up the response if it contains code blocks
        if "```" in answer_str:
            # Try to extract just the answer part
            lines = answer_str.split('\n')
            cleaned_lines = []
            in_code_block = False
            
            for line in lines:
                if line.strip().startswith('```'):
                    in_code_block = not in_code_block
                    continue
                if not in_code_block and line.strip():
                    cleaned_lines.append(line)
            
            if cleaned_lines:
                answer_str = '\n'.join(cleaned_lines).strip()
            else:
                # If all content was in code blocks, try to extract the last text
                answer_str = "Based on the data analysis, " + answer_str.split('```')[-1].strip()
        
        # Remove any remaining code-like text
        import re
        # Remove lines that look like code
        code_patterns = [
            r'^import\s+\w+',
            r'^def\s+\w+\s*\(',
            r'^class\s+\w+',
            r'^df\.',
            r'^print\(',
            r'^return\s+',
            r'^for\s+\w+\s+in',
            r'^while\s+',
            r'^if\s+',
            r'^else:',
            r'^elif\s+',
            r'^try:',
            r'^except:',
            r'^finally:',
            r'^with\s+',
            r'^lambda\s+',
            r'^@\w+',
        ]
        
        lines = answer_str.split('\n')
        filtered_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped and not any(re.match(pattern, stripped) for pattern in code_patterns):
                filtered_lines.append(line)
        
        answer_str = '\n'.join(filtered_lines).strip()
        
        # If answer is empty, provide a fallback
        if not answer_str:
            answer_str = "I've analyzed the data. Please try rephrasing your question for a more specific answer."
        
    except Exception as e:
        answer_str = f"Couldn't analyze the data: {str(e)}"
    
    return {"query_answer": answer_str, "next_action": "END"}
def generate_plots_node(state: PipelineState) -> Dict[str, Any]:
    df = state["df"]
    session_id = state["session_id"]
    
    # Check if dataframe is empty
    if df.empty:
        return {
            "query_answer": "Cannot generate plots because the dataset is empty. Please upload a valid CSV file.",
            "next_action": "END"
        }
    
    # Ensure proper data types for plotting
    for col in df.columns:
        # Try to convert string columns that look like numbers to numeric
        if df[col].dtype == 'object':
            try:
                # Remove any non-numeric characters for conversion
                cleaned = df[col].astype(str).str.replace(r'[^\d.\-]', '', regex=True)
                cleaned = cleaned.replace('', np.nan)
                converted = pd.to_numeric(cleaned, errors='coerce')
                if converted.notna().sum() / len(df) > 0.8:
                    df[col] = converted
            except:
                pass

    numerical_cols = df.select_dtypes(include=['number']).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
    
    if not numerical_cols:
        return {
            "query_answer": f"No numerical columns found for plotting.\n\nColumn Information:\n{get_column_info(df)}",
            "next_action": "END"
        }
    
    # Ensure we have at least 3 columns for the grid
    num_histograms = len(numerical_cols)
    num_bottom_plots = 3  # 2 Bar charts + 1 Scatter Plot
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
    img_path = f"{UPLOAD_DIR}/{session_id}_dashboard.png"
    plt.savefig(img_path, bbox_inches='tight', dpi=150)
    plt.close(fig)
    
    # Generate column info to include in response
    col_info = get_column_info(df)
    
    return {
        "query_answer": f"Dashboard plots generated successfully!\n\nColumn Information:\n{col_info}",
        "next_action": "END"
    }

# Define LangGraph workflow structure
workflow = StateGraph(PipelineState)
workflow.add_node("ask_questions", ask_questions)
workflow.add_node("generate_plots", generate_plots_node)
workflow.set_entry_point("ask_questions")
workflow.add_conditional_edges(
    "ask_questions",
    lambda state: state["next_action"],
    {
        "ask_questions": "ask_questions",  # This allows for multiple questions
        "generate_plots": "generate_plots",
        "END": END
    }
)
workflow.add_edge("generate_plots", END)
graph_agent = workflow.compile()

# ==========================================
# FastAPI Endpoints
# ==========================================
@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    session_id = str(uuid.uuid4())
    contents = await file.read()
    
    try:
        raw_df = pd.read_csv(io.BytesIO(contents))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error reading CSV: {str(e)}")
    
    # Check if dataframe is empty
    if raw_df.empty:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")
    
    # Process dataset modifications right at the door
    cleaned_df = clean_and_format(raw_df)
    sessions[session_id] = cleaned_df
    
    # Generate column info
    column_info = get_column_info(cleaned_df)
    
    return {
        "session_id": session_id, 
        "message": f"Dataset loaded & cleaned! {len(cleaned_df)} rows remaining.",
        "column_info": column_info,
        "row_count": len(cleaned_df)
    }

@app.post("/chat")
async def chat_interaction(session_id: str = Form(...), message: str = Form(...)):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session expired or invalid.")
        
    df = sessions[session_id]
    
    # Check if dataframe is empty
    if df.empty:
        return {
            "answer": "The dataset is empty. Please upload a valid CSV file with data.",
            "show_image": False
        }
    
    dummy_path = f"{UPLOAD_DIR}/{session_id}_data.csv"
    
    inputs = {
        "file_path": dummy_path, 
        "user_query": message, 
        "df": df,
        "session_id": session_id,
        "next_action": "",  # Initialize empty
        "query_answer": ""  # Initialize empty
    }
    
    output_state = graph_agent.invoke(inputs)
    
    # Check if the state ended with generate_plots
    has_image = output_state.get("next_action") == "generate_plots" or message.lower() in ['plot', 'plots', 'graph']
    
    return {
        "answer": output_state.get("query_answer", "Query processed."),
        "show_image": has_image
    }

@app.get("/get-image/{session_id}")
async def get_image(session_id: str):
    img_path = f"{UPLOAD_DIR}/{session_id}_dashboard.png"
    if os.path.exists(img_path):
        return FileResponse(img_path, media_type="image/png")
    raise HTTPException(status_code=404, detail="Dashboard image not generated yet.")

# ==========================================
# Additional endpoint for cleanup
# ==========================================
@app.delete("/session/{session_id}")
async def clear_session(session_id: str):
    if session_id in sessions:
        del sessions[session_id]
    # Optional: Delete associated image
    img_path = f"{UPLOAD_DIR}/{session_id}_dashboard.png"
    if os.path.exists(img_path):
        os.remove(img_path)
    # Delete CSV file if exists
    csv_path = f"{UPLOAD_DIR}/{session_id}_data.csv"
    if os.path.exists(csv_path):
        os.remove(csv_path)
    return {"message": "Session cleared"}

# ==========================================
# Additional endpoint to inspect data types
# ==========================================
@app.get("/data-info/{session_id}")
async def get_data_info(session_id: str):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session expired or invalid.")
    
    df = sessions[session_id]
    info = get_column_info(df)
    return {"info": info}

# ==========================================
# Health check endpoint
# ==========================================
@app.get("/health")
async def health_check():
    return {"status": "healthy", "active_sessions": len(sessions)}