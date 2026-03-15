import re
import PyPDF2
import pandas as pd

def extract_transactions_from_pdf(pdf_path):
    transactions = []
    
    with open(pdf_path, 'rb') as file:

        reader = PyPDF2.PdfReader(file) # Use PyPDF2.PdfReader or pypdf.PdfReader

        if reader.is_encrypted:
            reader.decrypt('08091998')

        for page_num in range(len(reader.pages)):
            page = reader.pages[page_num]
            text = page.extract_text()
            
            # Split text into lines for processing
            lines = text.split('\n')
            print(lines)
            
            # Define the regex pattern for a transaction
            # This is a generic example; it will likely need modification for your specific PDF.
            # Example pattern captures date, description, and amount (USD format)
            transaction_pattern = re.compile(
                r'(\d{2}-[A-Z]{3})\s+'                           # Date1
                r'(\d{2}-[A-Z]{3})\s+'                           # Date2
                r'(.+?)\s+'                                      # Description (non-greedy, ensures it stops before amount)
                r'(\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?)(?:\s+(CR|DR))?'  # Amount + optional CR/DR
            )

            transaction_pattern = re.compile(
                r'(\d{2}-[A-Z]{3})\s+'                           # Date1
                r'(\d{2}-[A-Z]{3})\s+'                           # Date2
                r'(.+?)\s+'                                      # Description (non-greedy, includes embedded numbers)
                r'(\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?)(?:\s+(CR|DR))?$'  # Amount + optional CR/DR, anchored at end
            )

            
            for line in lines:
                match = transaction_pattern.search(line)
                if match:
                    # Extract groups and append to list
                    date1, date2, description, amount, cr_dr = match.groups()
                    transactions.append({'Date1': date1, 'Date2': date2, 'Description': description.strip(), 'Amount': int(amount.replace('.', '').replace(',', '')), 'CR/DR': cr_dr if cr_dr else None})
                    
    # Convert to a pandas DataFrame
    df = pd.DataFrame(transactions)
    return df

# Usage:
pdf_file_path = '/Users/kennyprtm/Downloads/20082355_03022026_1770216145974.pdf'
transaction_df = extract_transactions_from_pdf(pdf_file_path)

# Display or save the data
print(transaction_df.head())
# transaction_df.to_csv('extracted_transactions.csv', index=False)