# data_preprocessing.py
import pandas as pd
import numpy as np
import os
import logging
from sklearn.model_selection import train_test_split
from pyspark.sql import SparkSession
import pyspark.sql.functions as F

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def preprocess_data(df):
    """
    Preprocess the diabetes dataset
    """
    logger.info("Starting preprocessing...")
    
    # Drop unnecessary columns
    df.drop(['SkinThickness', 'Insulin'], axis=1, inplace=True)
    logger.info("Dropped 'SkinThickness' and 'Insulin' columns")
    
    # Replace 0s in selected columns with median values
    zero_as_missing = ["Glucose", "BloodPressure", "BMI"]
    for col in zero_as_missing:
        df[col] = df[col].replace(0, np.nan)
        df[col].fillna(df[col].median(), inplace=True)
        logger.info(f"Replaced zeros in '{col}' with median: {df[col].median()}")
    
    return df

def split_data(df, test_size=0.3, val_size=0.15, random_state=7):
    """
    Split data into train, validation, and test sets
    """
    # First split: separate test set
    train_data, temp_data = train_test_split(
        df, 
        test_size=test_size, 
        random_state=random_state, 
        stratify=df["Outcome"]
    )
    
    # Second split: separate validation and test from temp
    val_data, test_data = train_test_split(
        temp_data, 
        test_size=0.5,  # This makes it 15% of original (50% of 30%)
        random_state=random_state, 
        stratify=temp_data["Outcome"]
    )
    
    logger.info(f"Train size: {len(train_data)} ({len(train_data)/len(df)*100:.1f}%)")
    logger.info(f"Validation size: {len(val_data)} ({len(val_data)/len(df)*100:.1f}%)")
    logger.info(f"Test size: {len(test_data)} ({len(test_data)/len(df)*100:.1f}%)")
    
    return train_data, val_data, test_data

def save_to_dbfs(df, path):
    """
    Save DataFrame to DBFS or local filesystem
    """
    # For local file system (works in Databricks too)
    df.to_csv(path, index=False)
    logger.info(f"Saved data to: {path}")
    return path

def save_to_delta(df, table_name, mode="overwrite"):
    """
    Save DataFrame as Delta table (recommended for Databricks)
    """
    spark = SparkSession.builder.getOrCreate()
    
    # Convert pandas to Spark DataFrame
    spark_df = spark.createDataFrame(df)
    
    # Save as Delta table
    spark_df.write.mode(mode).saveAsTable(table_name)
    logger.info(f"Saved to Delta table: {table_name}")
    
    return table_name

def main():
    """
    Main execution function
    """
    # Get current directory (where this script is)
    current_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Path to your data file (in same folder)
    input_file = os.path.join(current_dir, 'diabetes.csv')
    
    # Output paths - can use local or DBFS
    output_dir = os.path.join(current_dir, 'processed_data')
    os.makedirs(output_dir, exist_ok=True)
    
    # For DBFS storage (commented out)
    # output_dir = '/dbfs/FileStore/processed_data'
    
    logger.info("="*50)
    logger.info(f"Starting data preprocessing on Databricks")
    logger.info(f"Input file: {input_file}")
    logger.info(f"Output directory: {output_dir}")
    logger.info("="*50)
    
    # Check if file exists
    if not os.path.exists(input_file):
        logger.error(f"File not found: {input_file}")
        logger.error(f"Current directory: {current_dir}")
        logger.error(f"Files in current directory: {os.listdir(current_dir)}")
        raise FileNotFoundError(f"Input file not found: {input_file}")
    
    # Load data
    logger.info("Loading data...")
    df = pd.read_csv(input_file)
    logger.info(f"Data loaded. Shape: {df.shape}")
    logger.info(f"Columns: {df.columns.tolist()}")
    logger.info(f"Class distribution:\n{df['Outcome'].value_counts()}")
    
    # Preprocess
    df = preprocess_data(df)
    
    # Split
    train_data, val_data, test_data = split_data(df)
    
    # Save locally (for further processing in Databricks)
    train_path = os.path.join(output_dir, 'diabetes_train.csv')
    val_path = os.path.join(output_dir, 'diabetes_val.csv')
    test_path = os.path.join(output_dir, 'diabetes_test.csv')
    
    save_to_dbfs(train_data, train_path)
    save_to_dbfs(val_data, val_path)
    save_to_dbfs(test_data, test_path)
    
    # Optionally save as Delta tables (better for Databricks)
    # save_to_delta(train_data, 'diabetes_train_delta')
    # save_to_delta(val_data, 'diabetes_val_delta')
    # save_to_delta(test_data, 'diabetes_test_delta')
    
    logger.info("="*50)
    logger.info("Data preprocessing completed successfully!")
    logger.info(f"Files saved to: {output_dir}")
    logger.info("="*50)
    
    # Return summary
    summary = {
        'train_size': len(train_data),
        'val_size': len(val_data),
        'test_size': len(test_data),
        'train_path': train_path,
        'val_path': val_path,
        'test_path': test_path
    }
    
    print("\n📊 Processing Summary:")
    print(f"  - Train samples: {summary['train_size']}")
    print(f"  - Validation samples: {summary['val_size']}")
    print(f"  - Test samples: {summary['test_size']}")
    print(f"  - Output directory: {output_dir}")
    
    return summary

if __name__ == "__main__":
    # Run the preprocessing
    summary = main()