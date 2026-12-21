from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from ..extensions import limiter
from ..database import get_db
from ..models import Cart, User, CartProduct, Product
from ..models.cart import CartStatus
from ..features.accounts.access import require_customer
from pydantic import Field

router = APIRouter(
    prefix="/carts",
    tags=["carts"]
)

user_dependency = Annotated[User, Depends(require_customer)]

@router.get("", status_code=status.HTTP_200_OK)
@limiter.limit("10/minute")
async def get_cart(request: Request,
                   current_user: user_dependency,
                   db: Session = Depends(get_db)):
    cart = db.query(Cart).filter(Cart.user_id == current_user.id,
                                Cart.status == CartStatus.active).first()
    
    if cart is None:
        return []
        
    cartProducts = db.query(CartProduct).filter(CartProduct.cart_id == cart.id).all()
    
    return cartProducts


@router.post("/products/{product_id}")
@limiter.limit("30/minute")
async def add_product(request: Request, 
                          product_id: str, 
                          current_user: user_dependency,
                          db: Session = Depends(get_db)):
    cart = db.query(Cart).filter(Cart.user_id == current_user.id,
                                 Cart.status == CartStatus.active).first()
    
    if cart is None:
        cart = Cart(user_id = current_user.id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    
    cart_product = db.query(CartProduct).filter(CartProduct.cart_id == cart.id,
                                                CartProduct.product_id == product_id).first()
    
    if cart_product is None:
        product = db.query(Product).filter(Product.id == product_id).first()
        
        if product is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        
        cart_product = CartProduct(
            product_id=product_id,
            cart_id=cart.id,
            unit_price=product.price,
        )
        
        db.add(cart_product)
        db.commit()
        return {"detail": "Item added to cart"}
    
    cart_product.quantity += 1

    db.commit()
    db.refresh(cart_product) 
    
    return cart_product

@router.delete("/products/{product_id}")
@limiter.limit("30/minute")
async def remove_product(request: Request, 
                          product_id: str, 
                          current_user: user_dependency,
                          db: Session = Depends(get_db)):
    cart = db.query(Cart).filter(Cart.user_id == current_user.id,
                                 Cart.status == CartStatus.active).first()
    
    if cart is None:
        print("Cart Not Found. Creating a new Cart for user...")
        cart = Cart(user_id = current_user.id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    
    print(product_id)
    cart_product = db.query(CartProduct).filter(CartProduct.cart_id == cart.id,
                                                CartProduct.product_id == product_id).first()
    
    if cart_product is None:
        raise HTTPException(status_code=404, detail="Cart Product not found")
    
    cart_product.quantity -= 1
    
    if cart_product.quantity < 1:
        db.delete(cart_product)
        db.commit()
        return {"detail": "Item removed from cart"}
    
    db.commit()
    db.refresh(cart_product) 
    
    return cart_product


@router.post("/clear")
@limiter.limit("10/minute")
async def clear_cart(request: Request,
                     current_user: user_dependency,
                     db: Session = Depends(get_db)):
    cart = db.query(Cart).filter(Cart.user_id == current_user.id,
                                 Cart.status == CartStatus.active).first()

    if cart is None:
        return {"detail": "No active cart"}

    db.query(CartProduct).filter(CartProduct.cart_id == cart.id).delete(synchronize_session=False)
    cart.status = CartStatus.checked_out
    db.add(cart)
    db.commit()

    return {"detail": "Cart cleared"}


@router.delete("/clear")
@limiter.limit("10/minute")
async def clear_cart(request: Request,
                     current_user: user_dependency,
                     db: Session = Depends(get_db)):
    """Clear the active cart for the current user."""
    cart = db.query(Cart).filter(Cart.user_id == current_user.id,
                                 Cart.status == CartStatus.active).first()

    if cart is None:
        return {"detail": "Cart cleared"}
    db.query(CartProduct).filter(CartProduct.cart_id == cart.id).delete(synchronize_session=False)
    db.commit()

    return {"detail": "Cart cleared"}
