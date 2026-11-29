import Card from "./Card";

export default function CardList({invoices}){
    return(
        <>
            {invoices.map((invoice) => {
                return(
                    <Card id = {invoice.id} action = {invoice.action} details = {invoice.details} findings = {invoice.findings}/>
                )
            })}
        </>
    )
}