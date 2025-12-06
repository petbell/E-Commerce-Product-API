from fastapi import FastAPI, HTTPException, status, Query
from typing import Annotated, Optional
from sqlmodel import select
from schemas import ProductCreate, ProductResponse, ProductUpdate, ProductListResponse, generate_slug, apply_filters, apply_sorting
from models import Product
from database import SessionDep, create_db_and_table

app = FastAPI(title= "Products Store API" , version= "1.0.0")

@app.on_event("startup")
def on_startup():
    create_db_and_table()


@app.post("/product", response_model=ProductResponse, status_code = status.HTTP_201_CREATED)
def create_product ( tb_product : ProductCreate, session: SessionDep ):
    
    """Adds a new product to the **database** and autogenerates a slug

    Returns:
        Product (object): Product data added to the database
    """
    if not tb_product.slug:
        base_slug = generate_slug(tb_product.product_name)
        slug = base_slug
        
        # handle duplicate slugs by appending a number
        counter = 1
        statement = select(Product).where(Product.slug ==  base_slug)
        while session.exec(statement).first():
            slug = f"{base_slug}-{counter}"
            counter += 1
    else:
        slug = generate_slug(tb_product.product_name)
            
            
    
    # convert pydantic schema to database model
    tb_product = Product(**tb_product.model_dump())
    tb_product.slug = slug
    
    
    # or be explicit
    # tb_product = Product(product_name = tb_product.product_name,
    #                     price = tb_product.price,
    #                     tax = tb_product.tax)
    
    # or with sqlmodel, convert to table model with:     
    #tb_product = Product.from_orm(tb_product)
    
    # Save to database
    session.add(tb_product)
    session.commit()
    session.refresh(tb_product)
    return tb_product

@app.get("/products/", response_model= ProductListResponse, status_code =  status.HTTP_200_OK)
def get_products (session : SessionDep,skip : int = Query(0, ge=0), limit : int = Query(2, le=20),
                  min_price : Optional[float] = None, max_price : Optional[float] = None,
                  in_stock : Optional[bool] = None, search : Optional[str] = None,
                  sort_field : str = "price", direction : str = "asc"):
    # added offset skip and limit for pagination
    statement = select (Product).offset(skip).limit(limit)
    
    filter_statement = apply_filters(statement, min_price, max_price, in_stock, search)
    sort_statement = apply_sorting (filter_statement, "price", "desc" )
    products = session.exec(sort_statement).all()
    if not products:
        raise HTTPException (status_code= status.HTTP_400_BAD_REQUEST,
                             detail= "No products found")
        
    product_count = len (products)
    
    return {"count" : product_count,
            "page" : skip//limit +1,
            "page_size" : limit,
            "products" : products}

    
    
    
    
@app.get("/product/{id}", response_model=ProductResponse, status_code =  status.HTTP_200_OK)
def get_product (id : str, session : SessionDep):
    statement = select (Product).where(Product.product_id == id)
    product = session.exec(statement).first()
    if not product:
        raise HTTPException (status_code= status.HTTP_400_BAD_REQUEST,
                             detail= "No product found")
    return product

@app.patch("/product/{id}", response_model=ProductResponse)
def update_product (id: int,  updates: ProductUpdate, session: SessionDep):
    # Get uproduct from database
    statement = select (Product).where(Product.product_id == id)
    product = session.exec(statement).first()
    if not product:
        raise HTTPException (status_code= status.HTTP_400_BAD_REQUEST, 
                             detail= "Product not found")
        
    # Get only fields that were provided (exclude unset)
    update_data = updates.dict(exclude_unset= True) 
    
    # Update each field
    for key, value in update_data.items():
        setattr (product, key, value)
        
    # save eo database
    session.commit()
    session.refresh(product)
    return product
    

@app.delete("/product/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product (id :int, session : SessionDep):
    statement = select (Product).where(Product.product_id == id)
    product = session.exec(statement).first()
    if not product:
        raise HTTPException (status_code= status.HTTP_400_BAD_REQUEST, 
                             detail= "Product not found")
    # delete product from database
    session.delete(product)
    session.commit()
    return None