// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

import Link from 'next/link';
import { Product } from '../../protos/demo';
import ProductPrice from '../ProductPrice';
import Select from '../Select';
import * as S from './CartItems.styled';

const MAX_SELECTABLE_QUANTITY = 10;

interface IProps {
  product: Product;
  quantity: number;
  onQuantityChange(productId: string, newQuantity: number): void;
}

const CartItem = ({
  product: { id, name, picture, priceUsd = { units: 0, nanos: 0, currencyCode: 'USD' } },
  quantity,
  onQuantityChange,
}: IProps) => {
  const totalNanos = Number(priceUsd.nanos) * quantity;
  const linePrice = {
    units: Number(priceUsd.units) * quantity + Math.floor(totalNanos / 1_000_000_000),
    nanos: totalNanos % 1_000_000_000,
    currencyCode: priceUsd.currencyCode,
  };
  const quantityOptions = Array.from({ length: Math.max(MAX_SELECTABLE_QUANTITY, quantity) }, (_, i) => i + 1);

  return (
    <S.CartItem>
      <Link href={`/product/${id}`}>
        <S.NameContainer>
          <S.CartItemImage alt={name} src={picture ? "/images/products/" + picture : undefined} />
          <p>{name}</p>
        </S.NameContainer>
      </Link>
      <S.CartItemDetails>
        <Select value={quantity} onChange={e => onQuantityChange(id, +e.target.value)}>
          {quantityOptions.map(o => (
            <option key={o} value={o}>{o}</option>
          ))}
        </Select>
      </S.CartItemDetails>
      <S.CartItemDetails>
        <S.PriceContainer>
          <p>
            <ProductPrice price={priceUsd} />
          </p>
        </S.PriceContainer>
      </S.CartItemDetails>
      <S.CartItemDetails>
        <S.PriceContainer>
          <p>
            <ProductPrice price={linePrice} />
          </p>
        </S.PriceContainer>
      </S.CartItemDetails>
    </S.CartItem>
  );
};

export default CartItem;
