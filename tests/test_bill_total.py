from haq.pipeline import bill_total


def test_total_row_not_an_item_named_total():
    md = "5 Implant - Total knee prosthesis (cemented, PS) 1,18,000\n7 Surgical consumables 13,900\nTotal 3,23,040"
    assert bill_total(md) == 323040


def test_total_layouts():
    assert bill_total("| 9 | Kit | 1,500 |\n| | **Total** | **1,58,000** |") == 158000
    assert bill_total("| Total | | | **11,000** |") == 11000
    assert bill_total("<tr><td>Total</td><td>1,58,000</td></tr>") == 158000
    assert bill_total("Grand Total: Rs 45,000") == 45000
    assert bill_total("Net Total 9,999") == 9999
    assert bill_total("no total here 1,000") is None


def test_html_table_total_over_several_lines():
    md = "<table><tr>\n  <td>9</td>\n  <td>Kit</td>\n  <td>1,500</td>\n</tr>\n<tr>\n  <td></td>\n  <td><strong>Total</strong></td>\n  <td><strong>1,58,000</strong></td>\n</tr></table>"
    assert bill_total(md) == 158000
