import os
import tempfile
import pandas as pd
import matplotlib.pyplot as plt
import datetime

def generate_price_chart(times: list, prices: list, title: str) -> str:
    """
    Generates a line chart for the given times and prices and returns the file path.
    """
    if not times or not prices or len(times) != len(prices):
        return None
        
    try:
        # Convert timestamps to datetime
        dates = [datetime.datetime.fromtimestamp(t) for t in times]
        
        # Create a pandas dataframe
        df = pd.DataFrame({'Date': dates, 'Price': prices})
        df.set_index('Date', inplace=True)
        
        # Plot styling
        plt.style.use('dark_background')
        fig, ax = plt.subplots(figsize=(10, 5))
        
        ax.plot(df.index, df['Price'], color='#00d2ff', linewidth=2)
        
        # Fill under the line
        ax.fill_between(df.index, df['Price'], color='#00d2ff', alpha=0.1)
        
        ax.set_title(title, color='white', fontsize=14, pad=15)
        ax.set_ylabel('Price', color='white', fontsize=12)
        ax.grid(True, linestyle='--', alpha=0.3, color='gray')
        
        # Format axes
        ax.tick_params(colors='lightgray')
        for spine in ax.spines.values():
            spine.set_color('gray')
            
        fig.tight_layout()
        
        # Save to a temporary file
        fd, path = tempfile.mkstemp(suffix='.png')
        os.close(fd)
        fig.savefig(path, dpi=150, facecolor=fig.get_facecolor(), transparent=True)
        plt.close(fig)
        
        return path
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Error generating chart: {e}")
        return None
