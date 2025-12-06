from sqlmodel import SQLModel
import re
from typing import Optional
from models import Product


class ProductCreate (SQLModel):
    
    product_name : str 
    slug : str 
    price : float  
    tax  : float 
    
class ProductResponse (SQLModel):
    product_id : int     
    product_name : str
    slug : Optional [str] = None  
    in_stock : bool 
    price : float  
    
    tax  : float 
    
# to have a dictionary, the below schema needs to be added    
# that is after chANGING code to include item count in the get all products function
class ProductListResponse(SQLModel):
    count : int
    products : list[ProductResponse]
    # adding the following for pagination
    page : int
    page_size : int
    
    
    
class ProductUpdate (SQLModel):
    product_name : str
    in_stock : bool
    price : float
    tax : float
    
def generate_slug(text : str):
    """ Converts Product names to safe slug formats

    Args:
        text (str): Product name to change to slug

    Returns:
        A string: Formatted Slug
    """
    # convert to lower case
    slug = text.lower()
    # replace spaces with hyphens
    slug = slug.replace(' ', '-')
    # remove special characters except hyphens
    slug = re.sub(r'[^a-z0-9-]','',slug)
    # remove multiple consecutive hyphens
    slug = re.sub(r'-+','-',slug)
    # remove leading/trtailinghyphens
    slug = slug.strip('-')
    return slug

def apply_filters(statement, min_price : Optional[float] = None, max_price : Optional[float] = None,
                  in_stock : Optional[bool] = None, search : Optional[str] = None):
    """A helper function forsearch filters when using the get products function

    Args:
        statement (query): SQlmodel query to get products
        min_price (Optional[float], optional): Minimm price filter. Defaults to None.
        max_price (Optional[float], optional): Maximum price search filter. Defaults to None.
        in_stock (Optional[bool], optional): In stock filter. Defaults to None.
        search (Optional[str], optional): keyword search for product. Defaults to None.

    Returns:
        Query: Query with all the added filters to enhanced search
    """
    # AND Filters (must all match)
    if min_price:
        statement = statement.where(Product.price >= min_price)
    if max_price:
        statement = statement.where(Product.price <= max_price)
    if in_stock is not None:
        statement = statement.where(Product.in_stock == in_stock)       
    
    # add search functionality
    if search:
        search_val = f"%{search}%"
        statement =  statement.where(Product.product_name.ilike(search_val))
    
    return statement



def apply_sorting(statement, sort_field : str = "price" , direction : str= 'asc'):
    
    #Sort Conditions
    if direction.lower() == 'asc':
        statement = statement.order_by(Product.price.asc())
    else:
        statement = statement.order_by(Product.price.desc())
        
    return statement





#def paginate(products, skip: int = 0 , limit : int = 2):
 #   result = products.scalars().all()
    
    
    
    
    #product_count = len(result)
    #return {"count" : product_count,
     #       "page" : skip//limit +1,
      #      "page_size" : limit,
       #     "products" : products}
